# Desafio Técnico - Análise e Infraestrutura

Este projeto contém ferramentas de diagnóstico e propostas de arquitetura para resolver problemas de latência e indisponibilidade na `cotador-api`.

## Estrutura do Projeto
*   `log_analyzer.py`: Script de automação para análise de logs.
*   `INFRASTRUCTURE.md`: Documento de decisão arquitetural, observabilidade e resiliência.
*   `sample.log`: Arquivo de log de exemplo para validação.

---

## Parte 1: Executando a Análise de Logs

O script lê um arquivo de log, processa métricas de performance e alerta sobre anomalias.

### Pré-requisitos
*   Python 3.8+ (Biblioteca padrão apenas, **sem dependências externas**).

### Comando
```bash
python3 log_analyzer.py /caminho/para/seu_arquivo.log
```

### Exemplo de Uso
```bash
python3 log_analyzer.py sample.log
```

### Output Esperado (JSON)
O script exibirá um JSON no terminal contendo:
*   Total de requisições e taxas de erro.
*   Latências p95 e p99.
*   Top 5 endpoints problemáticos.
*   Flag de alerta (`triggered: true/false`) se os limites forem excedidos.

---

## Parte 2: Decisões de Infraestrutura

### 1. Como colocaria esse serviço em produção?

**Escolha:** **Containers (Docker) orquestrados por Kubernetes** (EKS/GKE/AKS).

**Justificativa:**
*   **Isolamento:** Ambiente idêntico em dev/staging/prod, eliminando "works on my machine".
*   **Escalabilidade Horizontal (HPA):** Auto-scaling baseado em CPU/memória ou métricas customizadas (ex: latência p95).
*   **Self-healing:** Kubernetes reinicia pods travados automaticamente via healthchecks.
*   **Custo-benefício:** VMs têm overhead de OS. Serverless (Lambda/Cloud Functions) pode ter cold-start latency inaceitável para uma API sensível.

**Alternativas descartadas:**
*   **VMs:** Desperdício de recursos, difícil auto-scaling.
*   **Serverless:** Cold start pode adicionar 200-500ms de latência na primeira requisição.

---

### 2. Como estruturaria logs, métricas e alertas?

#### Logs
*   **Formato:** JSON estruturado (facilita parsing automático).
*   **Coleta:** Fluentd/Filebeat como DaemonSet no Kubernetes.
*   **Armazenamento:** Elasticsearch (ELK Stack) ou AWS CloudWatch Logs.
*   **Retenção:** 30 dias para troubleshooting, depois arquivar em S3/GCS.

#### Métricas
*   **Stack:** Prometheus (scraping) + Grafana (visualização).
*   **Indicadores (RED Method):**
    *   **Rate:** Requisições/segundo por endpoint.
    *   **Errors:** Taxa de 4xx/5xx.
    *   **Duration:** Latência (p50, p95, p99).

#### Alertas
*   **Ferramenta:** Alertmanager (integrado ao Prometheus).
*   **Regras Críticas:**
    1.  `rate(http_requests_5xx) > 2%` por 5 minutos → PagerDuty.
    2.  `p95_latency > 800ms` por 5 minutos → Slack + PagerDuty.
    3.  `cpu_usage > 80%` ou `memory_usage > 85%` → Slack.

---

### 3. Melhorias de resiliência aplicadas

#### Timeouts
*   **Todas** as chamadas externas (banco, APIs) com timeout máximo de 5s.
*   Exemplo:
    ```python
    requests.get(url, timeout=5)
    db.query(sql, timeout=3)
    ```

#### Retries com Backoff Exponencial
*   Tentar novamente erros **transientes** (503, timeout de rede).
*   Não retryar erros **permanentes** (400, 404, 401).
*   Backoff: 100ms → 200ms → 400ms → 800ms (máx 3 tentativas).

#### Healthchecks
*   **Liveness Probe:** Verifica se o app está travado (GET `/health/live`).
    *   Falha → Kubernetes reinicia o pod.
*   **Readiness Probe:** Verifica se o app está pronto para tráfego (GET `/health/ready`).
    *   Falha → Remove pod do load balancer temporariamente.

#### Autoscaling
*   **Horizontal Pod Autoscaler (HPA):**
    *   Min: 3 replicas (alta disponibilidade).
    *   Max: 20 replicas.
    *   Trigger: CPU > 70% ou Latência P95 > 600ms.

#### Circuit Breaker
*   Se uma dependência (ex: banco) falha **5 vezes consecutivas**, abrir circuito por 30s.
*   Durante circuito aberto, falhar rápido (retornar 503) sem tentar acessar a dependência.
*   Após 30s, tentar **1 requisição de teste** (half-open). Se sucesso, fechar circuito.

---

### 4. Como evitar recorrência deste incidente?

#### Prevenção Proativa
1.  **Load Testing Contínuo:** Executar testes de carga semanais simulando picos de 2x-5x o tráfego normal.
2.  **Chaos Engineering:** Usar Chaos Monkey para derrubar pods aleatoriamente e validar auto-healing.
3.  **Code Review de Performance:** Revisar queries SQL para garantir uso de índices (evitar table scans).

#### Monitoramento Defensivo
4.  **SLOs (Service Level Objectives):**
    *   99.9% das requisições com latência < 500ms.
    *   Taxa de erro 5xx < 0.5%.
5.  **Alertas Preditivos:** Alertar se latência P95 > 600ms (antes de atingir 800ms crítico).

#### Processo de Deploy Seguro
6.  **Canary Deployment:** Liberar nova versão para 5% do tráfego, monitorar por 10 min. Se métricas OK, escalar para 100%.
7.  **Rollback Automático:** Se erro 5xx > 1% após deploy, reverter automaticamente para versão anterior.

#### Post-Mortem Estruturado
8.  **Template de Análise:**
    *   O que deu errado?
    *   Por que os alertas não detectaram antes?
    *   Que mudanças de código/infra previnem isso?
9.  **Action Items:** Cada incidente gera no mínimo 1 melhoria de monitoramento ou código.

---

## Decisões Técnicas do Script

*   **Python Puro:** Usa apenas `re`, `json`, `argparse` e `statistics` (YAGNI/KISS).
*   **Leitura em Stream:** Processa linha a linha para lidar com arquivos de GBs sem esgotar RAM.
*   **Regex Compilado:** Performance otimizada para parsing de milhares de linhas.
