# NLP Agent Studio για v0.49

Πηγαίος κώδικας εφαρμογής Windows για AI tool calling μέσω τοπικού MCP. Το AI εκτελείται στον υπολογιστή ή σε ρητά επιλεγμένο πάροχο, όχι στον ATmega. Δεν εγκαθίσταται μοντέλο AI ή EXE αυτόματα.

1. Εκτελέστε INSTALL.cmd και START.cmd. Επιλέξτε Python, `nlp_mcp_inventory.py`, πραγματική COM, κόμβους και gateway. Η τρέχουσα έκδοση Studio επιλέγει ρητά compact transport.
2. Για ενεργό scope συμπληρώστε το επιβεβαιωμένο ID και UID της πύλης (16 hex ψηφία), τα ακριβή pin/διευθύνσεις και επιβεβαιώστε συνδεσμολογία και άδεια. Χωρίς ενεργό scope η εφαρμογή είναι read-only. Το UID παραμένει στο τοπικό MCP και δεν συμπεριλαμβάνεται στα provider αποτελέσματα.
3. Επιλέξτε συμβατό endpoint και μοντέλο που υποστηρίζει tool calling. Η συναίνεση διαβίβασης δεδομένων στον πάροχο απαιτείται. Το API key δεν αποστέλλεται στον MCU.

Το Studio δεν προγραμματίζει firmware ή bootloader. Επαληθεύτηκαν 18 offline tests και το άνοιγμα/κλείσιμο GUI χωρίς COM. Δεν έγινε νέα δοκιμή πλήρους online AI provider στην παρούσα έκδοση.

[Οδηγός χρήσης v0.49](../docs/NLP_BUS_v049_Manual_GR.pdf) · [MCP εργαλεία](../docs/INVENTORY_MCP.md)
