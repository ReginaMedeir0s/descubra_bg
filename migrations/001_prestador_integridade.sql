-- Execute no SQL Editor do Neon. Não exclui registros.
-- Se houver duplicidades ou dados incompletos, a transação falha integralmente.
BEGIN;
LOCK TABLE public.prestador IN ACCESS EXCLUSIVE MODE;
CREATE UNIQUE INDEX IF NOT EXISTS prestador_cpf_normalizado_uq
ON public.prestador ((regexp_replace(cpf::text, '[^0-9]', '', 'g')))
WHERE cpf IS NOT NULL AND btrim(cpf::text) <> '';
CREATE UNIQUE INDEX IF NOT EXISTS prestador_cnpj_normalizado_uq
ON public.prestador ((regexp_replace(cnpj::text, '[^0-9]', '', 'g')))
WHERE cnpj IS NOT NULL AND btrim(cnpj::text) <> '';
ALTER TABLE public.prestador
ADD CONSTRAINT prestador_dados_obrigatorios_ck CHECK (
    nome IS NOT NULL AND btrim(nome) <> ''
    AND tipo IS NOT NULL AND tipo IN ('Pessoa Física', 'Pessoa Jurídica')
    AND telefone IS NOT NULL AND btrim(telefone::text) <> ''
    AND email IS NOT NULL AND btrim(email) <> ''
    AND (
      (tipo = 'Pessoa Física' AND cpf IS NOT NULL
       AND regexp_replace(cpf::text, '[^0-9]', '', 'g') ~ '^[0-9]{11}$'
       AND (cnpj IS NULL OR btrim(cnpj::text) = ''))
      OR
      (tipo = 'Pessoa Jurídica' AND cnpj IS NOT NULL
       AND regexp_replace(cnpj::text, '[^0-9]', '', 'g') ~ '^[0-9]{14}$'
       AND (cpf IS NULL OR btrim(cpf::text) = ''))
    )
);
COMMIT;
