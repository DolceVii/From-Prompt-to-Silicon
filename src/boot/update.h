#ifndef NLP_UPDATE_H
#define NLP_UPDATE_H
#include <stdint.h>
#define NLP_UID_LEN 11
#define NLP_PAGE 128
#define NLP_APP 1
#define NLP_STAGE1 2
#define NLP_APP_START 0x0000u
#define NLP_APP_META  0x6780u
#define NLP_S1_START  0x6800u
#define NLP_S1_META   0x6f80u
#define NLP_ROOT      0x7000u
#define NLP_VALID     0xa5
#define NLP_PENDING   0x5a
/* All multibyte wire fields use little-endian order. */
typedef struct __attribute__((packed)){
 uint8_t uid[NLP_UID_LEN],region;
 uint8_t version[4],length[2],image_tag[16],auth[16];
} nlp_manifest;
typedef struct {nlp_manifest m;uint8_t active;} nlp_update;
enum {NLP_OK=0,NLP_BAD=1,NLP_AUTH=2,NLP_FLASH=3,NLP_VERSION=4,NLP_NO_SESSION=5};
uint16_t nlp_u16(const uint8_t *p);
uint32_t nlp_u32(const uint8_t *p);
uint16_t nlp_region_start(uint8_t region);
uint16_t nlp_region_meta(uint8_t region);
uint8_t nlp_manifest_ok(const nlp_manifest*m,const uint8_t*uid,const uint8_t*key);
uint8_t nlp_begin(nlp_update*u,const nlp_manifest*m,const uint8_t*uid,const uint8_t*key);
uint8_t nlp_page(nlp_update*u,uint16_t index,const uint8_t *data,const uint8_t*tag,const uint8_t*key);
uint8_t nlp_finish(nlp_update*u,const uint8_t*key);
uint8_t nlp_boot_valid(uint8_t region,const uint8_t*uid,const uint8_t*key);
/* Backend verifies writes and bounds, with interruption-tolerant version floors. */
uint8_t nlp_flash_read(uint16_t addr);
uint8_t nlp_flash_write(uint16_t addr,const uint8_t*page);
uint8_t nlp_floor_get(uint8_t region,uint32_t*version);
uint8_t nlp_floor_set(uint8_t region,uint32_t version);
#endif
