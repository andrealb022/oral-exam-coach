# Basi di dati: appunti di esempio

*Materiale inventato per mostrare come funziona oral-exam-coach.*

## 1. Modello relazionale (lezione 2)
Una relazione è un insieme di tuple con lo stesso schema. Una **chiave** è un insieme minimale di attributi che identifica univocamente ogni tupla; la **chiave primaria** è quella scelta, e non può contenere valori nulli. Una **chiave esterna** collega una relazione a un'altra e garantisce l'integrità referenziale.

## 2. Normalizzazione (lezione 5)
Una **dipendenza funzionale** X → Y vale se tuple con lo stesso X hanno lo stesso Y. Una relazione è in **forma normale di Boyce-Codd (BCNF)** se per ogni dipendenza non banale X → Y, X è superchiave. La **terza forma normale (3NF)** ammette anche Y attributo primo. La normalizzazione riduce le ridondanze e le anomalie di inserimento, cancellazione e aggiornamento. La decomposizione deve essere **senza perdita** e, se possibile, **conservare le dipendenze**: in 3NF è sempre possibile, in BCNF no.

## 3. Transazioni (lezione 8)
Proprietà **ACID**: atomicità (tutto o niente), consistenza (vincoli rispettati), isolamento (esecuzioni concorrenti equivalenti a una seriale), durabilità (i commit sopravvivono ai guasti). Il **locking a due fasi (2PL)** garantisce la serializzabilità: prima si acquisiscono i lock, poi si rilasciano, mai il contrario. Il 2PL stretto rilascia i lock solo al commit ed evita le letture sporche.

## 4. Indici (lezione 10)
Un **B+-tree** è un albero bilanciato in cui i dati stanno nelle foglie, collegate tra loro: utile per ricerche per intervallo. Un **indice hash** è più veloce per l'uguaglianza ma inutile per gli intervalli. Un indice **clustered** ordina fisicamente i dati come la chiave dell'indice: ce n'è al massimo uno per tabella.
