#include "RadioTest.h"
#include "PolicyConfig.h"

module RadioTestC {
    uses interface Boot;
    uses interface SplitControl as RadioControl;
    uses interface Timer<TMilli> as SendTimer;
    uses interface Timer<TMilli> as GenerateTimer;
    uses interface AMSend;
    uses interface Receive;
    uses interface Packet;
}

implementation {

    enum {
        QUEUE_CAPACITY = 4,
        ACTIVE_TICKS = 128,
        SLEEP_TICKS = 2048,
        GENERATE_TICKS = (
            TRAFFIC_SCENARIO == 0 ? 2048 :
            TRAFFIC_SCENARIO == 1 ? 512 : 128
        ),
        DEADLINE_TICKS = 1024,
        MIN_SLEEP_TICKS = 128,
        MEDIUM_SLEEP_TICKS = 512,
        GUARD_TICKS = 64
    };

    message_t packet;

    bool radioOn = FALSE;
    bool busy = FALSE;
    // True only while the radio is stopped and its wake timer is armed.
    bool sleeping = FALSE;
    uint8_t sentThisService = 0;

    uint16_t sequence = 0;

    uint32_t trafficSlot = 0;

    // Circular FIFO Queue
    uint16_t queue[QUEUE_CAPACITY];
    uint32_t generatedAt[QUEUE_CAPACITY];

    uint8_t head = 0;
    uint8_t tail = 0;
    uint8_t queueSize = 0;

    // Performance counters
    uint32_t generatedCount = 0;
    uint32_t sentCount = 0;
    uint32_t droppedCount = 0;

    // Queue operations
    bool enqueue(uint16_t seq) {

        if (queueSize == QUEUE_CAPACITY) {
            return FALSE;
        }

        queue[tail] = seq;
        generatedAt[tail] = call GenerateTimer.getNow();
        tail = (tail + 1) % QUEUE_CAPACITY;
        queueSize++;

        return TRUE;
    }

    void dequeue() {

        if (queueSize > 0) {
            head = (head + 1) % QUEUE_CAPACITY;
            queueSize--;
        }
    }

    // Statistics
    void printStats() {

        dbg("RadioTest",
            "STATS: node=%u generated=%lu sent=%lu dropped=%lu queued=%u\n",
            TOS_NODE_ID,
            (unsigned long) generatedCount,
            (unsigned long) sentCount,
            (unsigned long) droppedCount,
            queueSize);
    }

    // Shorten an armed sleep timer only; never postpone a wake-up.
    // Timer timestamps are uint32_t and differences are bounded by a few seconds.
    void advanceWakeOnArrival() {
        uint32_t now, wakeAt, age, delay;
        int32_t remaining;

        if (SCHED_POLICY != 3 || !ENABLE_DEADLINE_RESCHEDULE ||
            !sleeping || radioOn || queueSize == 0 ||
            !call SendTimer.isRunning()) {
            return;
        }

        now = call SendTimer.getNow();
        wakeAt = call SendTimer.gett0() + call SendTimer.getdt();
        remaining = (int32_t)(wakeAt - now);
        if (remaining <= 1) {
            return; // Timer already due or about to fire.
        }

        age = now - generatedAt[head];
        // Use one tick rather than a zero-length timer when already urgent.
        if (age >= DEADLINE_TICKS - ACTIVE_TICKS - GUARD_TICKS) {
            delay = 1;
        } else {
            delay = DEADLINE_TICKS - ACTIVE_TICKS - GUARD_TICKS - age;
        }

        if (delay < (uint32_t)remaining) {
            dbg("RadioTest",
                "WAKE_ADVANCE: node=%u old_remaining=%lu new_delay=%lu age=%lu\n",
                TOS_NODE_ID, (unsigned long)remaining,
                (unsigned long)delay, (unsigned long)age);
            call SendTimer.startOneShotAt(now, delay);
        }
    }

    // Radio control

    uint32_t chooseSleepTicks() {

        uint32_t duration = (SCHED_POLICY == 1)
                            ? FIXED_SLEEP_TICKS : SLEEP_TICKS;
        uint32_t age = 0;
        uint32_t budget = 0;

        if (queueSize > 0) {
            age = call GenerateTimer.getNow()
                  - generatedAt[head];
        }

        // Queue-aware decision
        if (SCHED_POLICY >= 2) {

            if (queueSize >= 3) {
                duration = MIN_SLEEP_TICKS;
            }
            else if (queueSize == 2) {
                duration = MEDIUM_SLEEP_TICKS;
            }
            else {
                duration = SLEEP_TICKS;
            }
        }

        // Queue + Delay-aware decision
        if (SCHED_POLICY == 3 && queueSize > 0) {

            if (age + ACTIVE_TICKS + GUARD_TICKS
                >= DEADLINE_TICKS) {

                duration = MIN_SLEEP_TICKS;

            } else {

                budget = DEADLINE_TICKS
                         - age
                         - ACTIVE_TICKS
                         - GUARD_TICKS;

                if (budget < duration) {
                    duration = budget;
                }

                if (duration < MIN_SLEEP_TICKS) {
                    duration = MIN_SLEEP_TICKS;
                }
            }
        }

        dbg("RadioTest",
            "SLEEP_DECISION: policy=%u node=%u queue=%u age=%lu sleep=%lu\n",
            SCHED_POLICY,
            TOS_NODE_ID,
            queueSize,
            (unsigned long)age,
            (unsigned long)duration);

        return duration;
    }

    void startRadio() {

        error_t result;

        result = call RadioControl.start();

        if (result != SUCCESS) {
            dbg("RadioTest",
                "ERROR: Radio start rejected: %u\n",
                result);
        }
    }

    void stopRadio() {

        error_t result;

        result = call RadioControl.stop();

        if (result != SUCCESS) {
            dbg("RadioTest",
                "ERROR: Radio stop rejected: %u\n",
                result);
        }
    }

    // Boot

    void finishCycle() {

        sentThisService = 0;

        // Always-on policy
        if (SCHED_POLICY == 0) {

            call SendTimer.startOneShot(
                ACTIVE_TICKS
            );

        } else {

            stopRadio();
        }
    }

    event void Boot.booted() {

        dbg("RadioTest",
            "Node %u booted.\n",
            TOS_NODE_ID);

        dbg("RadioTest",
            "V2_CONFIG: node=%u policy=%u traffic=%u fixed=%u batch=%u arrival=%u\n",
            TOS_NODE_ID, SCHED_POLICY, TRAFFIC_SCENARIO,
            FIXED_SLEEP_TICKS, MAX_PACKETS_PER_SERVICE,
            ENABLE_DEADLINE_RESCHEDULE);

        if (TOS_NODE_ID != SINK_ID) {
            call GenerateTimer.startPeriodic(
                GENERATE_TICKS
            );
        }

        startRadio();
    }

    // Independent packet generation
    event void GenerateTimer.fired() {

        uint16_t newSequence;
        uint32_t phase;

        if (TRAFFIC_SCENARIO == 2) {

            trafficSlot++;

            phase = trafficSlot % 40;

            // Burst: from second 2 to second 4
            // Generate one packet every 128 ticks

            if (!(phase >= 16 && phase < 32)) {

                // Normal traffic:
                // Generate one packet per second

                if (trafficSlot % 8 != 0) {
                    return;
                }
            }
        }

        newSequence = sequence++;
        generatedCount++;

        if (enqueue(newSequence)) {

            dbg("RadioTest",
                "ENQUEUE: node=%u seq=%u queue=%u radio=%u\n",
                TOS_NODE_ID,
                newSequence,
                queueSize,
                radioOn);

            advanceWakeOnArrival();

        } else {

            droppedCount++;

            dbg("RadioTest",
                "OVERFLOW: node=%u seq=%u queue=%u\n",
                TOS_NODE_ID,
                newSequence,
                queueSize);
        }

        printStats();
    }

    // Radio start
    event void RadioControl.startDone(error_t error) {

        if (error != SUCCESS) {
            dbg("RadioTest",
                "ERROR: Radio start failed.\n");
            return;
        }

        radioOn = TRUE;
        sleeping = FALSE;
        sentThisService = 0;

        dbg("RadioTest",
            "RADIO_ON: node=%u queue=%u\n",
            TOS_NODE_ID,
            queueSize);

        if (TOS_NODE_ID != SINK_ID) {
            call SendTimer.startOneShot(
                ACTIVE_TICKS
            );
        }
    }

    // Radio stop
    event void RadioControl.stopDone(error_t error) {

        uint32_t sleepTicks;

        if (error != SUCCESS) {
            dbg("RadioTest",
                "ERROR: Radio stop failed.\n");
            return;
        }

        radioOn = FALSE;

        dbg("RadioTest",
            "RADIO_OFF: node=%u queue=%u\n",
            TOS_NODE_ID,
            queueSize);

        sleepTicks = chooseSleepTicks();
        sleeping = TRUE;

        call SendTimer.startOneShot(
            sleepTicks
        );
    }

    // Packet transmission
    event void SendTimer.fired() {

        radio_test_msg_t* payload;
        error_t result;

        if (TOS_NODE_ID == SINK_ID) {
            return;
        }

        if (!radioOn) {
            sleeping = FALSE;

            dbg("RadioTest",
                "WAKE_UP: node=%u queue=%u\n",
                TOS_NODE_ID,
                queueSize);

            startRadio();
            return;
        }

        if (busy) {
            return;
        }

        if (queueSize == 0) {

            dbg("RadioTest",
                "QUEUE_EMPTY: node=%u\n",
                TOS_NODE_ID);

            finishCycle();
            return;
        }

        payload = (radio_test_msg_t*)
            call Packet.getPayload(
                &packet,
                sizeof(radio_test_msg_t)
            );

        if (payload == NULL) {

            dbg("RadioTest",
                "ERROR: Invalid payload.\n");

            finishCycle();
            return;
        }

        payload->node_id = TOS_NODE_ID;
        payload->sequence = queue[head];

        dbg("RadioTest",
            "QUEUE_WAIT: node=%u seq=%u ticks=%lu deadline_exceeded=%u\n",
            TOS_NODE_ID,
            queue[head],
            (unsigned long)(call GenerateTimer.getNow() - generatedAt[head]),
            (call GenerateTimer.getNow() - generatedAt[head]) > DEADLINE_TICKS);


        result = call AMSend.send(
            SINK_ID,
            &packet,
            sizeof(radio_test_msg_t)
        );

        if (result == SUCCESS) {

            busy = TRUE;

            dbg("RadioTest",
                "TX_REQUEST: node=%u seq=%u queue=%u\n",
                TOS_NODE_ID,
                queue[head],
                queueSize);

        } else {

            dbg("RadioTest",
                "ERROR: Send rejected: %u\n",
                result);

            finishCycle();
        }
    }

    // Transmission completed
    event void AMSend.sendDone(
        message_t* msg,
        error_t error
    ) {

        if (msg != &packet) {
            return;
        }

        busy = FALSE;

        if (error == SUCCESS) {

            dbg("RadioTest",
                "DEQUEUE: node=%u seq=%u\n",
                TOS_NODE_ID,
                queue[head]);

            dequeue();
            sentCount++;
            sentThisService++;

        } else {

            dbg("RadioTest",
                "SEND_FAILED: node=%u status=%u\n",
                TOS_NODE_ID,
                error);
        }

        printStats();

        // One packet is in flight at a time. Continue only after sendDone.
        // Same service cap for all policies in the main V2 experiment.
        if (error == SUCCESS && queueSize > 0 &&
            sentThisService < MAX_PACKETS_PER_SERVICE) {
            dbg("RadioTest",
                "SERVICE_CONTINUE: node=%u completed=%u queued=%u\n",
                TOS_NODE_ID, sentThisService, queueSize);
            call SendTimer.startOneShot(1);
        } else {
            finishCycle();
        }
    }

    // Packet reception
    event message_t* Receive.receive(
        message_t* msg,
        void* payload,
        uint8_t len
    ) {

        radio_test_msg_t* received;

        if (TOS_NODE_ID == SINK_ID &&
            len == sizeof(radio_test_msg_t)) {

            received = (radio_test_msg_t*) payload;

            dbg("RadioTest",
                "RX: sink=%u source=%u seq=%u\n",
                TOS_NODE_ID,
                received->node_id,
                received->sequence);
        }

        return msg;
    }
}
