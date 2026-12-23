static void printHex(const uint8_t* bytes,uint8_t n) {
  while(n--){
    uint8_t b=*bytes++;uint8_t hi=b>>4,lo=b&15;
    Serial.write(hi<10?'0'+hi:'A'+hi-10);
    Serial.write(lo<10?'0'+lo:'A'+lo-10);
  }
}
