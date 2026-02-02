# Infraestrutura e Resiliência

## 1. Estratégia de Deploy (Produção)

**Recomendação:** Containerização com **Docker** orquestrado por **Kubernetes (EKS/GKE/AKS)**.

### Justificativa
*   **Isolamento:** Garante que o ambiente de execução seja idêntico ao de desenvolvimento, eliminando problemas de "works on my machine".
*   **Escalabilidade (HPA):** O Kubernetes permite escalar réplicas horizontalmente de forma automática baseada em CPU/Memória ou métricas customizadas (ex: latência), crucial para lidar com picos de carga.
*   **Self-healing:** Reinício automático de pods travados ou com falha de healthcheck.
*   **Custo-benefício:** VMs seriam desperdício de recurso para uma API (overhead de OS) e Serverless poderia ter problemas de *cold start* causando latência em uma API sensível (embora viável, Containers oferecem controle mais granular de latência).

---

## 2. Observabilidade: Logs, Métricas e Alertas

### Logs
*   **Estrutura:** Logs estruturados em **JSON** (como o output do script, mas cada linha do log da aplicação deve ser um JSON).
*   **Coleta:** `Fluentd` ou `Filebeat` rodando como sidecar ou DaemonSet.
*   **Armazenamento:** Elasticsearch (Stack ELK) ou AWS CloudWatch Logs.
*   **Por quê?** Facilita parsing automático e agregação por campos (method, status, path).

### Métricas
*   **Ferramenta:** Prometheus (scraping) + Grafana (visualização).
*   **Indicadores Chave (RED Method):**
    *   **Rate:** Requisições por segundo.
    *   **Errors:** Taxa de falhas (4xx/5xx).
    *   **Duration:** Latência (p50, p95, p99).

### Alertas
*   **Ferramenta:** Alertmanager.
*   **Regras Críticas:**
    1.  **Alta Taxa de Erro:** `rate(5xx) > 1%` por 5 min.
    2.  **Latência Elevada:** `p95_latency > 800ms` por 5 min.
    3.  **Saturação:** CPU/Ram > 80% nos pods.

---

## 3. Resiliência e Prevenção de Recorrência

Para evitar novos incidentes de latência e indisponibilidade:

### A. Aplicação (Código)
1.  **Timeouts Rígidos:** Configurar timeouts em **todas** as chamadas externas (banco, outras APIs). Nunca esperar indefinidamente.
2.  **Circuit Breaker:** Implementar padrão Circuit Breaker para falhar rápido se uma dependência estiver fora, evitando cascata de erros.
3.  **Retry com Backoff Exponencial:** Tentar novamente chamadas falhas (apenas para erros transientes), mas com espera crescente para não sobrecarregar o destino.

### B. Infraestrutura
1.  **Healthchecks (Liveness/Readiness):**
    *   `Liveness`: Reinicia o container se travar.
    *   `Readiness`: Só envia tráfego quando a app estiver 100% pronta.
2.  **Rate Limiting:** Proteger a API contra abusos ou picos anômalos de tráfego (Ex: Nginx Ingress Controller ou API Gateway).
3.  **Horizontal Pod Autoscaler (HPA):** Escalar automaticamente baseado em uso de CPU/Memória.

---

## 4. Plano de Ação Imediata (Post-Mortem)
1.  **Rollback:** Se o aumento de latência coincidiu com um deploy recente, reverter imediatamente.
2.  **Análise de Logs (Script):** Rodar o `log_analyzer.py` nos logs atuais para identificar se o erro é generalizado ou focado em um endpoint específico (ex: `/proposal` no exemplo tinha alta latência).
3.  **Fix:** Aplicar correção específica (cirúrgica) baseada na análise.