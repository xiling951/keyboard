// SPDX-License-Identifier: GPL-2.0-or-later
#define main only_u1
#include "test_qmk.c"
#undef main
extern void peer_init(void);
extern void peer_connect(void);
extern void peer_down(void);
extern void peer_resubscribe(unsigned i);
extern bool peer_step(const uint8_t *input,uint8_t *reply);
extern unsigned reports_sent(int id);
extern unsigned reports_released(int id);
extern bool peer_asleep(void);
static int lose_tx,lose_rx;
static unsigned previous_tx;
static matrix_row_t scanned[4];
static void tick(void){
    matrix_scan_custom(scanned);
    encoder_driver_task();
    bluetooth_task();
    housekeeping_task_kb();
    uint8_t reply[16],*frame=NULL;
    if(txCount!=previous_tx){
        assert(txCount==previous_tx+1);
        if(lose_tx)lose_tx--;else frame=tx;
        previous_tx=txCount;
    }
    if(peer_step(frame,reply)){
        if(lose_rx)lose_rx--;
        else{assert(rxpos==rxlen);memcpy(inq,reply,16);rxpos=0;rxlen=16;}
    }
    nowms++;
}
static void forward(unsigned ms){while(ms--)tick();}
int main(void){
    peer_init();board_init();encoder_driver_init();matrix_init_custom();
    bluetooth_init();keyboard_post_init_kb();
    forward(50);
    assert(!radio && armed && !waiting);
    // Exercise the actual matrix gesture and both UART endpoints.
    physical[3]=9;lose_tx=1;lose_rx=1;
    forward(1400);
    physical[3]=0;forward(90);
    assert(radio&&!armed&&!sg_power_ready()&&!sg_ready()&&lose_tx&&lose_rx);
    forward(400);
    assert(radio&&armed&&!sg_ready()&&!lose_tx&&!lose_rx);
    peer_connect();
    forward(710);
    assert(sg_ready()&&!sg_locked());
    report_mouse_t m={.v=-1};
    report_keyboard_t k={.mods=1,.keys={6}};
    for(int i=1;i<=4;i++)assert(reports_released(i)==1);
    unsigned initial=reports_sent(2);
    for(unsigned i=0;i<300;i++){
        lose_tx=i%7==0;
        lose_rx=i%11==0;
        bluetooth_send_mouse(&m);
        forward(55);
        assert(!count&&sg_ready()&&reports_sent(2)==initial+i+1);
    }
    puts("PASS - U1/U3 integrated handshake and 300 wheel events across sequence wrap with lost TX/ACK");
    bluetooth_send_keyboard(&k);forward(6);
    unsigned n=reports_sent(1);
    assert(n>1);
    peer_down();forward(190);
    assert(!sg_ready());
    for(int i=0;i<15;i++)bluetooth_send_keyboard(&k);
    assert(!count&&reports_sent(1)==n);
    forward(130); // U3 waits 280 ms after a disconnect before re-advertising.
    peer_connect();forward(750);assert(sg_ready());
    assert(reports_sent(1)==n+1&&reports_released(1)==2);
    puts("PASS - integrated disconnect, ignored offline input, neutral reconnect, no replay");
    bluetooth_send_system(0x82);bluetooth_send_consumer(0xe9);
    forward(16);
    assert(reports_sent(3)==3&&reports_sent(4)==3);
    unsigned wheelCount=reports_sent(2),wheelZeros=reports_released(2);
    bluetooth_send_mouse(&m);
    bluetooth_send_mouse(&m);
    assert(count==2);
    peer_resubscribe(2);
    forward(180);
    assert(!count&&sg_ready()&&!sg_locked()&&reports_sent(2)==reports_released(2)+wheelCount-wheelZeros);
    assert(reports_released(2)>wheelZeros);
    wheelCount=reports_sent(2);
    bluetooth_send_mouse(&m);forward(20);
    assert(!count&&reports_sent(2)==wheelCount+1);
    puts("PASS - integrated same-link resubscription drops both queued wheel events and accepts only the fresh one");
    physical[3]=9;forward(1260);
    physical[3]=0;forward(80);
    assert(!radio&&armed&&!waiting);
    peer_down();forward(1300);
    assert(peer_asleep()&&host==CONNECTION_HOST_USB);
    puts("PASS - integrated system and media notifications, switch to wired, peer sleep request");
    return 0;
}
