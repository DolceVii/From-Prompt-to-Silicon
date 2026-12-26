/* Bounded volatile, owner-serialized shared memory. No arbitrary SRAM access.
 * The epoch is initialized by OPEN with a nonzero fresh client nonce after reboot.
 * A version cannot wrap: CAS fails at UINT32_MAX instead of permitting ABA. */
#ifndef NLP_SHARED_MEM_H
#define NLP_SHARED_MEM_H
#include <stdint.h>
#include <string.h>
#define SM_BLOCKS 2U
#define SM_BYTES 32U
enum { SM_OK=0,SM_BAD_EPOCH=1,SM_BAD_RANGE=2,SM_CONFLICT=3,SM_EXHAUSTED=4,SM_BAD_OPCODE=5,SM_TX_MISMATCH=9 };
/* Last successful extended CAS only. Identity is (origin, operation, owner).
 * Mutable payload must match exactly for replay; no unbounded replay history. */
typedef struct { uint32_t operation; uint8_t origin[11],block,offset,length; } sm_last_cas;
typedef struct { uint32_t epoch,version[SM_BLOCKS]; uint8_t bytes[SM_BLOCKS][SM_BYTES]; sm_last_cas last; } nlp_shared_mem;
static inline uint8_t sm_open(nlp_shared_mem *s,uint32_t proposal,uint32_t *epoch) {
 if(!proposal)return SM_BAD_EPOCH;
 if(!s->epoch){s->epoch=proposal;for(uint8_t i=0;i<SM_BLOCKS;i++)s->version[i]=0;memset(s->bytes,0,sizeof s->bytes);s->last.operation=0;}
 *epoch=s->epoch;return SM_OK;
}
static inline uint8_t sm_validate(const nlp_shared_mem *s,uint32_t epoch,uint8_t block,uint8_t offset,uint8_t len) {
 if(!epoch||epoch!=s->epoch)return SM_BAD_EPOCH;
 if(block>=SM_BLOCKS||!len||offset>=SM_BYTES||len>SM_BYTES-offset)return SM_BAD_RANGE;
 return SM_OK;
}
static inline uint8_t sm_read(const nlp_shared_mem *s,uint32_t epoch,uint8_t block,uint8_t offset,uint8_t len,uint8_t *out,uint32_t *version) {
 uint8_t rc=sm_validate(s,epoch,block,offset,len);if(rc)return rc;
 memcpy(out,s->bytes[block]+offset,len);*version=s->version[block];return SM_OK;
}
static inline uint8_t sm_cas(nlp_shared_mem *s,uint32_t epoch,uint8_t block,uint8_t offset,uint8_t len,uint32_t expected,const uint8_t *in,uint32_t *version) {
 uint8_t rc=sm_validate(s,epoch,block,offset,len);if(rc)return rc;
 *version=s->version[block];if(*version!=expected)return SM_CONFLICT;
 if(*version==UINT32_MAX)return SM_EXHAUSTED;
 memcpy(s->bytes[block]+offset,in,len);s->last.operation=0;*version=++s->version[block];return SM_OK;
}
/* Exact replay of the most recent committed transaction yields the same ACK
 * without a second write. Any later successful write invalidates this cache. */
static inline uint8_t sm_cas_tx(nlp_shared_mem *s,uint32_t epoch,uint8_t block,uint8_t offset,uint8_t len,uint32_t expected,const uint8_t *in,const uint8_t *origin,uint32_t operation,uint32_t *version,uint8_t *replayed) {
 *replayed=0;
 uint8_t rc=sm_validate(s,epoch,block,offset,len);if(rc)return rc;
 *version=s->version[block];
 if(!operation)return SM_BAD_RANGE;
 if(s->last.operation==operation&&!memcmp(s->last.origin,origin,11)){
  if(s->last.block!=block||s->last.offset!=offset||s->last.length!=len||expected==UINT32_MAX||*version!=expected+1||memcmp(s->bytes[block]+offset,in,len))return SM_TX_MISMATCH;
  *replayed=1;return SM_OK;
 }
 rc=sm_cas(s,epoch,block,offset,len,expected,in,version);
 if(!rc){s->last.operation=operation;memcpy(s->last.origin,origin,11);s->last.block=block;s->last.offset=offset;s->last.length=len;}
 return rc;
}
#endif
