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
        QUEUE_CAPACITY = CONFIG_QUEUE_CAPACITY,
        ACTIVE_TICKS = 128,
        SLEEP_TICKS = 2048,
        GENERATE_TICKS = (
            TRAFFIC_SCENARIO == 0 ? 2048 :
            TRAFFIC_SCENARIO == 1 ? 512 : 128
        ),
        DEADLINE_TICKS = CONFIG_DEADLINE_TICKS,
        MIN_SLEEP_TICKS = 128,
        MEDIUM_SLEEP_TICKS = 512,
        GUARD_TICKS = 64
    };

    message_t packet;

    bool radioOn = FALSE;
    bool busy = FALSE;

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

    // Radio control

    uint32_t chooseSleepTicks() {

        uint32_t duration = SLEEP_TICKS;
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
            "CONFIG: policy=%u deadline=%u capacity=%u\n",
            SCHED_POLICY,
            DEADLINE_TICKS,
            QUEUE_CAPACITY);


        dbg("RadioTest",
            "Node %u booted.\n",
            TOS_NODE_ID);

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

        } else {

            dbg("RadioTest",
                "SEND_FAILED: node=%u status=%u\n",
                TOS_NODE_ID,
                error);
        }

        printStats();

        finishCycle();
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
