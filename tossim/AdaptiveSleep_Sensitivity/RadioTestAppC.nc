#include "RadioTest.h"

configuration RadioTestAppC {
}

implementation {

    components MainC;
    components RadioTestC as App;

    components ActiveMessageC;

    components new TimerMilliC() as SendTimer;
    components new TimerMilliC() as GenerateTimer;

    components new AMSenderC(AM_RADIO_TEST)
        as Sender;

    components new AMReceiverC(AM_RADIO_TEST)
        as Receiver;

    App.Boot -> MainC.Boot;
    App.RadioControl -> ActiveMessageC;

    App.SendTimer -> SendTimer;
    App.GenerateTimer -> GenerateTimer;

    App.AMSend -> Sender;
    App.Packet -> Sender;
    App.Receive -> Receiver;
}
