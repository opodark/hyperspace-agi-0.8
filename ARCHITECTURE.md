# HyperSpace Architecture v5.8 Full

## Obiettivo

Portare la memoria degli agenti da uno store persistente a un sistema con validazione, quarantena, promozione e relazioni esplicite tra ricordi, mantenendo il runtime compatibile con worker Docker locali e Ollama.

## Layers

1. API Layer
2. Application Layer
3. Orchestration Layer
4. Runtime Layer
5. Memory Layer
6. Validation Graph Layer
7. Dream Layer asincrono
8. Execution Layer con worker Docker e Ollama

## Novità v5.8

### Validation graph

Relazioni supportate:
- `supports`
- `contradicts`
- `derived_from`
- `promotes_to`

### Quarantena

Le memorie speculative passano prima in quarantine. Solo memorie con punteggio sufficiente e contraddizione bassa possono essere promosse.

### Dream scoring

Ogni dream produce:
- `coherence_score`
- `novelty_score`
- `support_score`
- `contradiction_score`
- `promotion_candidates`

### Principio di sicurezza

Le memorie speculative non entrano mai direttamente nel contesto trusted del worker. Sono visibili solo a dream processor, validator e query esplicite di analisi.

### Roadmap v5.9

- multi-agent validation voting
- contradiction-aware retrieval
- memory TTL per tier
- dream replay controllato
- graph export in Mermaid/JSON
