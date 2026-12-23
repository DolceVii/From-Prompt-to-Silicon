static uint32_t nameKey(const char*s){uint32_t h=2166136261UL;while(*s){h^=(uint8_t)*s++;h*=16777619UL;}return h;}
static bool validName(const char*s){uint8_t n=0;while(n<17&&s[n]){char c=s[n++];if(!(c>='A'&&c<='Z')&&!(c>='0'&&c<='9')&&c!='_'&&c!='-')return false;}return n&&n<=16;}
static bool validUnit(const char*s){uint8_t i=0;while(i<5&&s[i]){if(s[i]<33||s[i]>126)return false;i++;}return i<=4;}