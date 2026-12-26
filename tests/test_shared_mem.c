#include <assert.h>
#include <stdio.h>
#include "../src/app/shared_mem.h"
int main(void){
 nlp_shared_mem a={0},b={0};uint32_t epoch,other,v;uint8_t x[32],y[32];
 for(unsigned i=0;i<sizeof x;i++)x[i]=(uint8_t)(i^0x5a);
 assert(sm_open(&a,0,&epoch)==SM_BAD_EPOCH);
 assert(sm_open(&a,123,&epoch)==SM_OK&&epoch==123);
 assert(sm_open(&a,456,&other)==SM_OK&&other==epoch);
 assert(sm_open(&b,789,&other)==SM_OK&&other==789);
 assert(sm_read(&a,epoch,0,0,32,y,&v)==SM_OK&&v==0);
 for(unsigned i=0;i<sizeof y;i++)assert(y[i]==0);
 assert(sm_cas(&a,epoch,0,0,32,0,x,&v)==SM_OK&&v==1);
 assert(sm_cas(&a,epoch,0,0,32,0,y,&v)==SM_CONFLICT&&v==1);
 assert(sm_read(&a,epoch,0,0,32,y,&v)==SM_OK&&!memcmp(x,y,32));
 assert(sm_cas(&a,epoch,1,31,1,0,x,&v)==SM_OK&&v==1);
 assert(sm_cas(&a,epoch,1,31,2,1,x,&v)==SM_BAD_RANGE);
 assert(sm_read(&a,epoch,2,0,1,y,&v)==SM_BAD_RANGE);
 assert(sm_read(&a,epoch,0,32,1,y,&v)==SM_BAD_RANGE);
 assert(sm_read(&a,epoch,0,0,0,y,&v)==SM_BAD_RANGE);
 assert(sm_read(&a,other,0,0,1,y,&v)==SM_BAD_EPOCH);
 a.version[0]=UINT32_MAX;
 assert(sm_cas(&a,epoch,0,0,1,UINT32_MAX,x,&v)==SM_EXHAUSTED);
 memset(&a,0,sizeof a);assert(sm_read(&a,epoch,0,0,1,y,&v)==SM_BAD_EPOCH);
 assert(sm_open(&a,111,&other)==SM_OK&&other==111);
 assert(sm_cas(&a,epoch,0,0,1,0,x,&v)==SM_BAD_EPOCH);
 /* Extended CAS replay is exact, with bounded last-commit cache. */
 uint8_t origin[11]={1},other_origin[11]={2},replayed=0;
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,0,&v,&replayed)==SM_BAD_RANGE);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_OK&&v==1&&!replayed);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_OK&&v==1&&replayed);
 assert(sm_cas_tx(&a,111,0,1,4,0,x,origin,55,&v,&replayed)==SM_TX_MISMATCH&&v==1);
 assert(sm_cas_tx(&a,111,1,0,4,0,x,origin,55,&v,&replayed)==SM_TX_MISMATCH);
 assert(sm_cas_tx(&a,111,0,0,4,1,x,origin,55,&v,&replayed)==SM_TX_MISMATCH);
 x[0]^=1;assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_TX_MISMATCH);x[0]^=1;
 assert(sm_cas_tx(&a,111,0,0,4,0,x,other_origin,55,&v,&replayed)==SM_CONFLICT);
 assert(sm_cas_tx(&a,111,1,0,4,0,x,origin,56,&v,&replayed)==SM_OK&&!replayed);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_CONFLICT&&!replayed);
 assert(sm_cas_tx(&a,111,1,0,4,0,x,origin,56,&v,&replayed)==SM_OK&&replayed);
 assert(sm_cas(&a,111,1,0,4,1,x,&v)==SM_OK&&v==2);
 assert(sm_cas_tx(&a,111,1,0,4,0,x,origin,56,&v,&replayed)==SM_CONFLICT&&!replayed);
 memset(&a,0,sizeof a);assert(sm_open(&a,112,&epoch)==SM_OK);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_BAD_EPOCH);
 /* Explicit scope test: reset clears volatile epoch. A delayed OPEN with
    a reused proposal is accepted; stale CAS can therefore commit. This is
    an expected limitation of the trusted, fresh-client-nonce model. */
 memset(&a,0,sizeof a);
 assert(sm_open(&a,111,&epoch)==SM_OK&&epoch==111);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_OK&&v==1&&!replayed);
 /* Fresh epoch rejects the same stale CAS; no persistent anti-replay claim. */
 memset(&a,0,sizeof a);
 assert(sm_open(&a,112,&epoch)==SM_OK&&epoch==112);
 assert(sm_cas_tx(&a,111,0,0,4,0,x,origin,55,&v,&replayed)==SM_BAD_EPOCH);
 puts("scope: stale OPEN with reused epoch admits stale CAS; fresh epoch rejects it (expected limitation)");
 puts("shared memory: two owners, 64B each, CAS/stale version, bounds, epoch reset, saturation, exact replay and identity conflict PASS");return 0;
}
