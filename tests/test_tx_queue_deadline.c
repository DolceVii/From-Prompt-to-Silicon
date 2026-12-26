#include <assert.h>
#include <stdio.h>
#include "../src/app/tx_queue_deadline.h"
int main(void){
 nlp_tx_age a={100,200,300};
 assert(!nlp_tx_expired(699,a.active)&&nlp_tx_expired(700,a.active));
 nlp_tx_promote_age(&a);assert(a.active==200&&a.pending==300);
 assert(!nlp_tx_expired(799,a.active)&&nlp_tx_expired(800,a.active));
 nlp_tx_promote_age(&a);assert(a.active==300);
 assert(nlp_tx_expired(900,a.active));
 a.active=65500;assert(!nlp_tx_expired(563,a.active)&&nlp_tx_expired(564,a.active));
 puts("TX deadline: original enqueue age, two promotions, threshold and timer wrap PASS");return 0;
}
