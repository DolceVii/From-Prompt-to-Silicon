#include <assert.h>
#include <stdio.h>
#include "../src/app/maintenance_lease.h"
int main(void){
 nlp_maintenance m={0}; unsigned n=0;
 #define T(x) do{assert(x);++n;}while(0)
 T(maintenance_command(&m,0,0,0,100)==0&&!m.active);
 T(maintenance_command(&m,1,0,2000,100)==1);
 T(maintenance_command(&m,1,1,1999,100)==1);
 T(maintenance_command(&m,1,1,20001,100)==1);
 T(maintenance_command(&m,1,1,20000,64000)==0&&m.active&&m.token==1);
 T(maintenance_remaining(&m,64000)==20000);
 T(!maintenance_expire(&m,1000)&&maintenance_remaining(&m,1000)==17464);
 T(maintenance_command(&m,1,2,10000,1000)==2&&m.token==1);
 T(maintenance_command(&m,2,2,0,1000)==2&&m.active);
 T(maintenance_command(&m,1,1,2000,1000)==0&&m.until==3000);
 T(!maintenance_expire(&m,2999)&&maintenance_remaining(&m,2999)==1);
 T(maintenance_expire(&m,3000)&&!m.active&&!m.token);
 T(maintenance_command(&m,1,2,10000,3001)==0&&m.token==2);
 T(maintenance_command(&m,2,2,1,3002)==1&&m.active);
 T(maintenance_command(&m,2,2,0,3002)==0&&!m.active);
 T(maintenance_command(&m,2,2,0,3003)==0&&!m.active);
 T(maintenance_command(&m,3,2,0,3003)==1);
 T(maintenance_remaining(&m,3003)==0);
 printf("%u maintenance lease assertions passed\n",n);
 return 0;
}
