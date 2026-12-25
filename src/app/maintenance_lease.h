#ifndef NLP_MAINTENANCE_LEASE_H
#define NLP_MAINTENANCE_LEASE_H
#include <stdint.h>
/* All TTL values <32768ms; modular Timer0 deadline safe across wrap. */
typedef struct {uint16_t token,until;uint8_t active;} nlp_maintenance;
static inline uint8_t maintenance_expire(nlp_maintenance *m,uint16_t now){
 if(m->active&&(int16_t)(now-m->until)>=0){m->active=0;m->token=0;return 1;}return 0;
}
static inline uint8_t maintenance_command(nlp_maintenance *m,uint8_t action,uint16_t token,uint16_t ttl,uint16_t now){
 if(action==0)return 0;
 if(!token)return 1;
 if(action==1){
  if(ttl<2000||ttl>20000)return 1;
  if(m->active&&m->token!=token)return 2;
  m->token=token;m->until=now+ttl;m->active=1;return 0;
 }
 if(action==2){
  if(ttl)return 1;
  if(m->active&&m->token!=token)return 2;
  m->active=0;m->token=0;return 0;
 }
 return 1;
}
static inline uint16_t maintenance_remaining(const nlp_maintenance *m,uint16_t now){return m->active?(uint16_t)(m->until-now):0;}
#endif
