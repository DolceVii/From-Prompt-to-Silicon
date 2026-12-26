/* Optional decoded packet capture. Reuses the raw-edge trace memory;
 * never silently treats a damaged frame as CRC-valid. */
#ifndef NLP_PACKET_TRACE_H
#define NLP_PACKET_TRACE_H
#include <stdint.h>
enum { PKT_IDLE=0, PKT_ARMED=1, PKT_FULL=2, PKT_PARTIAL=3, PKT_TIMEOUT=4 };
enum { PKT_END_FRAME=0, PKT_BAD_LENGTH=1, PKT_BYTE_GAP=2 };
#define PKT_TRACE_CAPACITY 162
#define PKT_ANY_OP 255
typedef struct { uint8_t state,filter,count,crc_ok,reason; uint16_t start,end,deadline; } nlp_packet_trace;
static inline void pkt_arm(nlp_packet_trace *s,uint8_t filter,uint16_t now) {
 s->state=PKT_ARMED;s->filter=filter;s->count=s->crc_ok=s->reason=0;
 s->start=s->end=0;s->deadline=(uint16_t)(now+1500);
}
static inline uint8_t pkt_match(const nlp_packet_trace *s,const uint8_t *b,uint8_t n) {
 return s->state==PKT_ARMED&&n&&n<=PKT_TRACE_CAPACITY&&(s->filter==PKT_ANY_OP||(n>=3&&b[2]==s->filter));
}
static inline uint8_t pkt_finish(nlp_packet_trace *s,volatile uint8_t *data,const uint8_t *b,uint8_t n,uint8_t valid,uint8_t reason,uint16_t now) {
 if(!pkt_match(s,b,n))return 0;
 for(uint8_t i=0;i<n;i++)data[i]=b[i];
 s->count=n;s->reason=reason;s->crc_ok=reason==PKT_END_FRAME&&valid;
 s->end=now;s->state=reason==PKT_END_FRAME?PKT_FULL:PKT_PARTIAL;return 1;
}
static inline void pkt_expire(nlp_packet_trace *s,uint16_t now) {
 if(s->state==PKT_ARMED&&(int16_t)(now-s->deadline)>=0){s->state=PKT_TIMEOUT;s->end=now;}
}
#endif
