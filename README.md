# Emissor Fiscal — SaaS multiempresa

Projeto inicial. Não está homologado nem autorizado para emissão em produção.

## Arquitetura
Aplicação web, PostgreSQL persistente, autenticação por empresa, permissões, trilha de auditoria, armazenamento protegido de XML e documentos auxiliares. Credenciais individuais por CNPJ, criptografadas em repouso; nunca no Git. Homologação por padrão e produção somente após validação.

## Integrações
- NF-e, NFS-e, CT-e, MDF-e: adaptador para API fiscal real (Focus NFe como opção técnica inicial, sujeito a contratação e validação de cobertura).
- CIOT: integração separada com ANTT para operações elegíveis ou instituição de pagamento autorizada para TAC/equiparados. Nunca gerar números fictícios.
- Consultar situação antes de repetir transmissão de resultado incerto. Protocolo e XML oficial devem ser arquivados. Não confundir envio, processamento e autorização.

## Referências
- https://doc.focusnfe.com.br/reference/introducao
- https://doc.focusnfe.com.br/docs/operacoes-disponiveis-na-api
- https://www.gov.br/antt/pt-br/assuntos/cargas/ciot-para-todos-1

## Critérios de liberação
Cadastro fiscal validado, autorização do responsável pela empresa, credenciais por ambiente, teste de isolamento de dados, validação de schemas e tributos (inclusive IBS/CBS conforme vigência), testes de emissão e eventos em homologação, confirmação de autorização oficial, armazenamento e restauração de backup, revisão contábil e de segurança. CIOT depende de credenciamento/contratação conforme operação.

## Escopo
Cadastro de empresas e usuários; clientes, produtos, serviços, veículos e motoristas; emissão e consulta; cancelamento e encerramento quando aplicável; integração NF-e → CT-e → MDF-e e CIOT; relatórios e painel administrativo. Não habilitar emissão simulada em produção.
