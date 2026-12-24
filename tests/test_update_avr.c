#include "../src/boot/update.h"
#include "../src/common/mac.h"
#include <string.h>
volatile uint8_t test_result;
void nlp_boot_tick(void){}
__attribute__((noinline)) void tests_done(void){asm volatile("nop");}
static uint8_t page0[NLP_PAGE],meta[NLP_PAGE],fail_write;
static uint32_t floor;
static uint16_t writes;
uint8_t nlp_flash_read(uint16_t a){
 if(a>=NLP_S1_START && a<NLP_S1_START+NLP_PAGE)return page0[a-NLP_S1_START];
 if(a>=NLP_S1_META && a<NLP_S1_META+NLP_PAGE)return meta[a-NLP_S1_META];
 return 0xff;
}
uint8_t nlp_flash_write(uint16_t a,const uint8_t*p){
 uint8_t *d=a==NLP_S1_START?page0:a==NLP_S1_META?meta:0;
 if(!d)return 0;
 writes++;
 if(fail_write){memcpy(d,p,32);fail_write=0;return 0;}
 memcpy(d,p,NLP_PAGE);return 1;
}
uint8_t nlp_floor_get(uint8_t r,uint32_t*v){if(r!=NLP_STAGE1)return 0;*v=floor;return 1;}
uint8_t nlp_floor_set(uint8_t r,uint32_t v){if(r!=NLP_STAGE1)return 0;floor=v;return 1;}
static const uint8_t key[16]={1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16};
static const uint8_t uid[11]={1,9,8,7,6,5,4,3,2,1,0};
static void tag(uint8_t dom,const uint8_t*a,uint16_t n,const uint8_t*b,uint16_t m,uint8_t*out){
 nlp_mac c;nlp_mac_init(&c,key);nlp_mac_add(&c,&dom,1);nlp_mac_add(&c,a,n);nlp_mac_add(&c,b,m);nlp_mac_final(&c,out);
}
static void make(nlp_manifest*m,const uint8_t*data,uint8_t version){
 memset(m,0,sizeof(*m));memcpy(m->uid,uid,11);m->region=NLP_STAGE1;m->version[0]=version;m->length[0]=128;
 nlp_mac c;uint8_t dom=0xd0,ff[16];memset(ff,0xff,16);nlp_mac_init(&c,key);
 nlp_mac_add(&c,&dom,1);nlp_mac_add(&c,(uint8_t*)m,18);nlp_mac_add(&c,data,128);
 for(uint16_t i=128;i<NLP_S1_META-NLP_S1_START;i+=16)nlp_mac_add(&c,ff,16);
 nlp_mac_final(&c,m->image_tag);
 tag(0xb0,(uint8_t*)m,sizeof(*m)-16,0,0,m->auth);
}
#define CHECK(x,n) do{if(!(x)){test_result=(n);tests_done();while(1){}}}while(0)
int main(void){
 memset(page0,0xff,sizeof(page0));memset(meta,0xff,sizeof(meta));
 uint8_t data[128],auth_page[16],prefix[18];for(uint8_t i=0;i<128;i++)data[i]=i;
 nlp_manifest m;nlp_update u={0};make(&m,data,1);
 CHECK(!nlp_boot_valid(NLP_STAGE1,uid,key),1);
 m.uid[0]^=1;CHECK(nlp_begin(&u,&m,uid,key)==NLP_AUTH,2);m.uid[0]^=1;
 CHECK(nlp_begin(&u,&m,uid,key)==NLP_OK,3);CHECK(floor==1,4);
 CHECK(!nlp_boot_valid(NLP_STAGE1,uid,key),5);
 memcpy(prefix,m.auth,16);prefix[16]=prefix[17]=0;
 tag(0xb1,prefix,18,data,128,auth_page);
 CHECK(nlp_page(&u,100,data,auth_page,key)==NLP_BAD,6);
 auth_page[0]^=1;CHECK(nlp_page(&u,0,data,auth_page,key)==NLP_AUTH,7);auth_page[0]^=1;
 CHECK(nlp_finish(&u,key)==NLP_AUTH,8);
 fail_write=1;CHECK(nlp_page(&u,0,data,auth_page,key)==NLP_FLASH,9);
 CHECK(!nlp_boot_valid(NLP_STAGE1,uid,key),10);
 u.active=0;CHECK(nlp_page(&u,0,data,auth_page,key)==NLP_NO_SESSION,11);
 CHECK(nlp_begin(&u,&m,uid,key)==NLP_OK,12);
 CHECK(nlp_page(&u,0,data,auth_page,key)==NLP_OK,13);
 uint16_t before=writes;CHECK(nlp_page(&u,0,data,auth_page,key)==NLP_OK&&writes==before,14);
 CHECK(nlp_finish(&u,key)==NLP_OK,15);CHECK(nlp_boot_valid(NLP_STAGE1,uid,key),16);
 page0[7]^=1;CHECK(!nlp_boot_valid(NLP_STAGE1,uid,key),17);page0[7]^=1;
 make(&m,data,2);CHECK(nlp_begin(&u,&m,uid,key)==NLP_OK,18);
 make(&m,data,1);CHECK(nlp_begin(&u,&m,uid,key)==NLP_VERSION,19);
 CHECK(!nlp_boot_valid(NLP_STAGE1,uid,key),20);
 test_result=0xa5;tests_done();while(1){}
}
