# Host feature pipeline για experimental TinyML bus health

Αυτόνομος Python υπολογισμός χαρακτηριστικών, χωρίς COM, API, inference ή ενεργοποίηση υλικού. Δεν αλλάζει τον δοκιμασμένο host και δεν στέλνει τίποτα στον MCU.

Model/feature ID: nlpbus-health-120-v1. Απαιτείται ξεχωριστή επαλήθευση του νέου μοντέλου, όχι το παλιό synthetic OP14. Οι τέσσερις τιμές είναι candidate payload signed int8, όχι πρόβλεψη. Μη χρησιμοποιηθεί για πραγματική διάγνωση ή αυτόματο έλεγχο.

## Είσοδος
Ρητό JSON με model_id, observed_at (ISO 8601 με ζώνη ώρας), source (caller_declared_measured ή synthetic), context=unloaded_120_reads, discovery (counts uid/mcu/marker/cap, seen_nodes, ok) και read_ms (40 αυστηρά θετικές, πεπερασμένες μετρήσεις για καθέναν από τους κόμβους 1,2,3). Εναλλακτικά timing_summary με median_ms/max_ms/count_over100ms/count_over500ms και ρητό samples_per_node με 40 για κάθε κόμβο. Η περίληψη δεν επιβεβαιώνει ακατέργαστα δεδομένα.

Το discovery απαιτεί 3/3/3/3 και seen_nodes 1,2,3 χωρίς σφάλματα. Ανεπαρκές discovery παράγει ξεχωριστή ένδειξη, όχι χαρακτηριστικά για inference. Απόρριψη stale ή future sample (5 λεπτά), μεικτού φορτίου, ελλιπών ή άκυρων τιμών. Replay της ιστορικής μέτρησης γίνεται μόνο με ρητό --as-of και σημαίνεται ως historical replay.

## Χαρακτηριστικά και κανονικοποίηση
- median: μέσος των δύο κεντρικών ταξινομημένων τιμών, round-half-up(median_ms) - 64.
- max: round-half-up(max_ms/4) - 24.
- Πλήθος τιμών αυστηρά πάνω από 100 ms: 2 * count - 64.
- Πλήθος τιμών αυστηρά πάνω από 500 ms: 8 * count - 64.
- Όλες οι τιμές περιορίζονται στο [-128,127] και δηλώνεται saturation.

Οι είσοδοι αναφέρονται όπως δηλώθηκαν από τον καλούντα, δεν είναι αυτόματα αποδεδειγμένη μέτρηση ή ταυτοποίηση. Δεν χρησιμοποιείται training ή μοντέλο για πλήρη διάγνωση βλάβης.

## Δοκιμή/χρήση
python -m unittest -v
python health_features.py sample.json --as-of 2026-12-24T12:00:00+00:00

Η έξοδος εμφανίζει εξηγήσιμα χαρακτηριστικά, signed_int8, provenance, saturation, advisory_only=true, hardware_control=false, diagnosis=false και inference_allowed=false. Τα δεδομένα του νέου candidate δεν αποστέλλονται σε παλιό firmware.
