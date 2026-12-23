#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include <string>
#include <random>
#include "../NLP_BUS_v041/NLP_CommandCode.h"

int main(){
 const char* names[]={"IO","FW","HELP","STATUS","REGEN","CONFIG","NODE","CLEAR","DISCOVER","DESCRIBE","FIRMWARE","IDENTIFY","TURN","GET","SET"};
 auto reference=[&](const std::string&s){for(uint8_t i=0;i<15;i++)if(s==names[i])return (CommandCode)(i+1);return CMD_UNKNOWN;};
 for(const char* name:names){
  std::string s(name);assert(commandCode(s.c_str())==reference(s));
  for(size_t j=0;j<=s.size();j++){
   auto part=s.substr(0,j);assert(commandCode(part.c_str())==reference(part));
   for(int c=1;c<256;c++){
    auto t=s;t.insert(j,1,(char)c);assert(commandCode(t.c_str())==reference(t));
    if(j<s.size()){t=s;t[j]=(char)c;assert(commandCode(t.c_str())==reference(t));}
   }
  }
 }
 std::mt19937 rng(1735);for(int i=0;i<50000;i++){
  std::string s;for(unsigned j=rng()%18;j;j--)s+=(char)(1+rng()%255);
  assert(commandCode(s.c_str())==reference(s));
 }
 puts("Native exact command lookup: all deterministic mutation and 50,000 fuzz cases passed");
}
