INSERT INTO documents
(id, filename, mime_type, document_type, status, content_hash, page_count, supplier_id)
VALUES
('doc_demo_001','demo_contrat_fournisseur.pdf','application/pdf',
 'supplier_contract','indexed',
 '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef',
 3,'sup_demo')
ON CONFLICT (id) DO NOTHING;

INSERT INTO chunks (id, document_id, content, page, chunk_index)
VALUES ('chunk_demo_001','doc_demo_001',
 'Exemple fictif : le fournisseur respecte le délai de livraison convenu.',
 1,0)
ON CONFLICT (id) DO NOTHING;
