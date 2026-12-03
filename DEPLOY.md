# Instalação inicial em homologação

Clone o repositório. Copie .env.example para .env. Gere SECRET_KEY aleatória (openssl rand -hex 32), POSTGRES_PASSWORD (openssl rand -hex 24), FERNET_KEY (chave Fernet de 32 bytes codificada base64 URL-safe). Configure DATABASE_URL com a senha gerada. Mantenha o arquivo privado e guarde a chave Fernet em backup protegido. Execute docker compose up -d --build. Configure proxy HTTPS para 127.0.0.1:8086. Não exponha o PostgreSQL. Em teste local HTTP apenas, COOKIE_SECURE=0.

Backup: pg_dump do banco fiscal e backup separado das chaves; testar restauração. O volume fiscal_data não deve ser removido. Não executar down -v.

Limitações: MVP técnico não homologado, cadastro não verifica titularidade de CNPJ, sem verificação de e-mail, recuperação de senha, limitação de tentativas, administração, cobrança, migrações, formulários fiscais completos, XML/PDF, eventos, validação tributária ou integração CIOT. Não disponibilizar para clientes antes de completar essas etapas. Produção intencionalmente indisponível.
