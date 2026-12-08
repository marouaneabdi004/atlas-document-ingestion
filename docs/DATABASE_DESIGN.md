# Conception de la base — ATLAS M4

## Exigences reprises du cahier des charges
- PostgreSQL 16 comme base relationnelle, avec JSONB, migrations, recherche full-text et pgvector.
- Neo4j 5 Community pour le Knowledge Graph.
- Docker Compose pour le déploiement MVP.
- Airflow est optionnel et post-MVP.
- Modèle partagé : Document, Chunk, Entity, Relationship, Citation, Claim.

## Tables proposées dans ce starter
- `documents` : métadonnées, statut, hash SHA-256, nombre de pages et fournisseur.
- `chunks` : texte découpé, page, index et vecteur (à valider avec M2).
- `entities` et `relationships` : informations relationnelles de support/provenance ; le graphe principal reste dans Neo4j.
- `citations`, `claims`, `claim_citations` : traçabilité des sources et affirmations.

## Choix à valider avec l'équipe
1. Convention d'identifiants (UUID ou chaînes `doc_...`).
2. Règles de déduplication et comportement si deux fichiers ont le même SHA-256.
3. Dimension réelle des embeddings avec M2. Le starter utilise 1024 à titre de proposition pour BGE-M3.
4. Champs et responsabilité de chaque table avec M1/M2/M3.
5. Stratégie de suppression PostgreSQL + Neo4j et gestion des migrations.

Le cahier des charges fixe les objets et les grandes technologies, pas tous les détails SQL de ce fichier : ce schéma est une proposition initiale à faire valider.
