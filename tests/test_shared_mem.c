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
 puts("shared memory: two owners, 64B each, CAS/stale version, bounds, epoch reset and saturation PASS");return 0;
}
