#pragma once
#include <stdint.h>
#if defined(__AVR__)
#include <avr/pgmspace.h>
#define NLP_COMMAND_STORAGE PROGMEM
#define NLP_COMMAND_READ(p) pgm_read_byte(p)
#else
#define NLP_COMMAND_STORAGE
#define NLP_COMMAND_READ(p) ((uint8_t)*(p))
#endif

enum CommandCode:uint8_t {
 CMD_UNKNOWN, CMD_IO, CMD_FW, CMD_HELP, CMD_STATUS, CMD_REGEN, CMD_CONFIG,
 CMD_NODE, CMD_CLEAR, CMD_DISCOVER, CMD_DESCRIBE, CMD_FIRMWARE, CMD_IDENTIFY,
 CMD_TURN, CMD_GET, CMD_SET
};
// Exact token lookup. Frequent binary gateway commands appear first. No hash
// collisions or prefix acceptance. All argument validation remains in parse().
static CommandCode commandCode(const char* token){
 static const char words[] NLP_COMMAND_STORAGE = "IO\0FW\0HELP\0STATUS\0REGEN\0CONFIG\0NODE\0CLEAR\0DISCOVER\0DESCRIBE\0FIRMWARE\0IDENTIFY\0TURN\0GET\0SET\0";
 const char* p=words;
 for(uint8_t i=1;i<=CMD_SET;i++){
  const char* t=token;uint8_t c;
  while((c=NLP_COMMAND_READ(p++)) && c==(uint8_t)*t)t++;
  if(!c && !*t)return (CommandCode)i;
  while(c)c=NLP_COMMAND_READ(p++);
 }
 return CMD_UNKNOWN;
}
#undef NLP_COMMAND_STORAGE
#undef NLP_COMMAND_READ
