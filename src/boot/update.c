#include "update.h"
#include "../common/mac.h"
#include <string.h>
extern void nlp_boot_tick(void);
uint16_t nlp_u16(const uint8_t*p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
uint32_t nlp_u32(const uint8_t*p){return (uint32_t)nlp_u16(p)|((uint32_t)nlp_u16(p+2)<<16);}
uint16_t nlp_region_start(uint8_t r){return r==NLP_APP?NLP_APP_START:NLP_S1_START;}
uint16_t nlp_region_meta(uint8_t r){return r==NLP_APP?NLP_APP_META:NLP_S1_META;}
static void start_mac(nlp_mac*c,const uint8_t*key,uint8_t domain){nlp_mac_init(c,key);nlp_mac_add(c,&domain,1);}
uint8_t nlp_manifest_ok(const nlp_manifest*m,const uint8_t*uid,const uint8_t*key){
 if((m->region!=NLP_APP&&m->region!=NLP_STAGE1)||memcmp(m->uid,uid,NLP_UID_LEN))return 0;
 uint16_t n=nlp_u16(m->length),max=nlp_region_meta(m->region)-nlp_region_start(m->region);
 if(!nlp_u32(m->version)||!n||n>max)return 0;
 nlp_mac c;uint8_t tag[16];start_mac(&c,key,0xb0);
 nlp_mac_add(&c,(const uint8_t*)m,sizeof(*m)-16);nlp_mac_final(&c,tag);
 return nlp_tag_equal(tag,m->auth);
}
static uint8_t meta_write(const nlp_manifest*m,uint8_t state){
 uint8_t page[NLP_PAGE];memset(page,0xff,sizeof(page));memcpy(page,m,sizeof(*m));page[sizeof(*m)]=state;
 return nlp_flash_write(nlp_region_meta(m->region),page);
}
static uint8_t image_ok(const nlp_manifest*m,const uint8_t*key){
 nlp_mac c;uint8_t tag[16],b[16];start_mac(&c,key,0xd0);
 nlp_mac_add(&c,(const uint8_t*)m,18); /* UID + region + version + length */
 uint16_t start=nlp_region_start(m->region),end=nlp_region_meta(m->region);
 for(uint16_t a=start;a<end;a+=sizeof(b)){for(uint8_t i=0;i<sizeof(b);i++)b[i]=nlp_flash_read(a+i);nlp_mac_add(&c,b,sizeof(b));nlp_boot_tick();}
 nlp_mac_final(&c,tag);return nlp_tag_equal(tag,m->image_tag);
}
uint8_t nlp_begin(nlp_update*u,const nlp_manifest*m,const uint8_t*uid,const uint8_t*key){
 if(!nlp_manifest_ok(m,uid,key))return NLP_AUTH;
 u->active=0;
 uint32_t floor,v=nlp_u32(m->version);
 if(!nlp_floor_get(m->region,&floor)||v<floor)return NLP_VERSION;
 if(v==floor){
  /* Allow the same version to recover or retry the same authenticated image.
     The issuer must not authenticate different images with the same version. */
 }else if(!nlp_floor_set(m->region,v))return NLP_FLASH;
 if(!meta_write(m,NLP_PENDING))return NLP_FLASH;
 memcpy(&u->m,m,sizeof(*m));u->active=1;return NLP_OK;
}
uint8_t nlp_page(nlp_update*u,uint16_t i,const uint8_t*data,const uint8_t*tag,const uint8_t*key){
 if(!u->active)return NLP_NO_SESSION;
 uint16_t start=nlp_region_start(u->m.region),meta=nlp_region_meta(u->m.region);
 if(i>=(meta-start)/NLP_PAGE)return NLP_BAD;
 uint8_t idx[2]={(uint8_t)i,(uint8_t)(i>>8)},actual[16];
 nlp_mac c;start_mac(&c,key,0xb1);nlp_mac_add(&c,u->m.auth,16);nlp_mac_add(&c,idx,2);
 nlp_mac_add(&c,data,NLP_PAGE);nlp_mac_final(&c,actual);if(!nlp_tag_equal(actual,tag))return NLP_AUTH;
 uint16_t addr=start+i*NLP_PAGE;
 /* Skip writing a page that already matches. */
 uint8_t same=1;for(uint8_t j=0;j<NLP_PAGE;j++)if(nlp_flash_read(addr+j)!=data[j]){same=0;break;}
 return (same||nlp_flash_write(addr,data))?NLP_OK:NLP_FLASH;
}
uint8_t nlp_finish(nlp_update*u,const uint8_t*key){
 if(!u->active)return NLP_NO_SESSION;
 if(!image_ok(&u->m,key))return NLP_AUTH;
 if(!meta_write(&u->m,NLP_VALID))return NLP_FLASH;
 u->active=0;return NLP_OK;
}
uint8_t nlp_boot_valid(uint8_t region,const uint8_t*uid,const uint8_t*key){
 if(region!=NLP_APP&&region!=NLP_STAGE1)return 0;
 uint16_t meta=nlp_region_meta(region);
 if(nlp_flash_read(meta+sizeof(nlp_manifest))!=NLP_VALID)return 0;
 nlp_manifest m;uint8_t*p=(uint8_t*)&m;
 for(uint8_t i=0;i<sizeof(m);i++)p[i]=nlp_flash_read(meta+i);
 uint32_t floor;
 return m.region==region&&nlp_manifest_ok(&m,uid,key)&&nlp_floor_get(region,&floor)&&nlp_u32(m.version)==floor&&image_ok(&m,key);
}
