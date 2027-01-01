#ifndef D8_TRANSFER_H
#define D8_TRANSFER_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define D8_RX_OP 0x78u
#define D8_RX_UID "FAPTEST-RX1"
#define D8_RX_MAX 262144u
#define D8_RX_CHUNK 80u
#define D8_RX_TAG 32u
#define D8_RX_NONCE 16u
#define D8_RX_PAIR 48u

typedef struct {uint32_t h[8], length; uint8_t block[64]; size_t used;} D8Sha;
void d8_sha_init(D8Sha* s);
void d8_sha_update(D8Sha* s,const uint8_t* b,size_t n);
void d8_sha_final(D8Sha* s,uint8_t out[32]);
void d8_hmac(const uint8_t key[32],const uint8_t* b,size_t n,uint8_t out[32]);
void d8_wipe(void* p,size_t n);
bool d8_equal(const uint8_t* a,const uint8_t* b,size_t n);

typedef enum {D8_READY,D8_RECEIVING,D8_VERIFIED,D8_FAILED} D8Status;
typedef struct {
    bool (*begin)(void* ctx,uint32_t length);
    bool (*write)(void* ctx,const uint8_t* data,size_t n);
    bool (*verify_commit)(void* ctx,uint32_t length,const uint8_t digest[32]);
    void* ctx;
} D8Storage;
typedef struct {
    uint8_t key[32],nonce[16],digest[32]; uint32_t length,done,rejected;
    D8Status status; D8Storage storage;
} D8Receiver;
void d8_receiver_init(D8Receiver* r,const uint8_t pair[D8_RX_PAIR],D8Storage storage);
void d8_receiver_feed(D8Receiver* r,const uint8_t* payload,size_t n);
#endif
