#ifndef RADIO_TEST_H
#define RADIO_TEST_H

enum {
    AM_RADIO_TEST = 10,
    SINK_ID = 0
};

typedef nx_struct radio_test_msg {
    nx_uint16_t node_id;
    nx_uint16_t sequence;
} radio_test_msg_t;

#endif
