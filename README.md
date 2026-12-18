# Campus Eats on Kubernetes

## Verified deployment

[Kind run 3](https://github.com/LochanSharmaa/SSED-ESE-Set-B/actions/runs/50258362913) passed on commit 920e5a8. Both v1 images were pushed to GHCR. The browser test placed an order and the controlled latency test reached Firing. [Download screenshots and rule state](https://github.com/LochanSharmaa/SSED-ESE-Set-B/actions/runs/50258362913/artifacts/17208729666) while signed in to GitHub before 18 March 2027.

[Local cluster output](evidence/local-kind.txt) shows five ready pods, a bound PVC, a successful order, the UP target and all four query results. [Workflow excerpts](evidence/alert-and-images.txt) record the alert transitions and the frontend and backend digests, in that order.

## Architecture

The Angular client uses relative URLs. Nginx forwards /api/ to Spring Boot at backend:8080. Spring inserts demo orders into MySQL on the data PVC. The menu is static. Prometheus scrapes the backend directly every 15 seconds. Grafana reads the dashboard and alert from generated ConfigMaps.

## Build and deploy

Use Bash with Docker, Python 3, kubectl, Kind and a default StorageClass. Run from the repository root. For an existing lab cluster omit cluster creation and use registry images accessible to the nodes.

```bash
kind create cluster --name food
for app in frontend backend; do
  image=ghcr.io/lochansharmaa/food-$app:v1
  docker build -t "$image" "$app"
  kind load docker-image "$image" --name food
done
python3 credentials.py
kubectl apply -k .
kubectl -n food-ordering wait --for=condition=Available deployment --all --timeout=400s
kubectl -n food-ordering get pods,svc,pvc
```

Run credentials.py once. Kustomize generates the Secret from ignored credentials.env. Keep it private and reuse it with the same PVC. MySQL initializes its users only on first boot. This lab uses an unencrypted internal database connection. Use verified TLS outside a local cluster.

For registry publication, sign in with docker login ghcr.io and push both tags after verification. The Food deployment workflow automates build, Kind checks and publication on master in the fork when Actions is enabled. Check the run before relying on [frontend](https://github.com/users/LochanSharmaa/packages/container/package/food-frontend) or [backend](https://github.com/users/LochanSharmaa/packages/container/package/food-backend). Private packages require pull credentials. Local Kind loading works independently.

```bash
docker push ghcr.io/lochansharmaa/food-frontend:v1
docker push ghcr.io/lochansharmaa/food-backend:v1
```

## Live checks

Use NodePort 30080 on a reachable node or run these forwards. Keep the shell open.

```bash
kubectl -n food-ordering port-forward svc/frontend 8081:80 &
kubectl -n food-ordering port-forward svc/backend 8080:8080 &
kubectl -n food-ordering port-forward svc/prometheus 9090:9090 &
kubectl -n food-ordering port-forward svc/grafana 3000:3000 &
sleep 15
python3 verify.py
```

Open [Campus Eats](http://localhost:8081) and click Place demo order. Expect a FOOD- identifier. The script posts one order via Nginx, generates menu traffic for 50 seconds and checks [metrics](http://localhost:8080/actuator/prometheus), [target health](http://localhost:9090/targets), Grafana provisioning and panel results. Save the output with pod, service and PVC status. Sign into [Grafana](http://localhost:3000/d/food-performance) as admin with GRAFANA_PASSWORD from credentials.env.

## PromQL

Run each query in [Prometheus](http://localhost:9090/graph). Save the results and the dashboard after at least two scrapes.

```promql
sum(rate(http_server_requests_seconds_count[5m]))
```

Total requests per second averaged over five minutes, including probes.

```promql
histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket[5m])))
```

The estimated 95th percentile in seconds uses cumulative bucket rates grouped by upper bound.

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
```

Server errors per second. The dashboard adds a zero fallback for absent error series. Check the fourth panel alongside it. The up metric reports scrape availability, not individual Pod readiness. This stack does not install kube-state-metrics.

## Controlled alert demonstration

In a disposable lab, enable a 1.5 second delay only for menu requests. The alert evaluates every 30 seconds, requires 30 requests in five minutes and fires after two continuous minutes above one second. No data returns OK. Inspect Alerting → Alert rules → Food API p95 above one second. Capture Pending and Firing.

```bash
kubectl -n food-ordering set env deployment/backend DEMO_DELAY_MS=1500
kubectl -n food-ordering rollout status deployment/backend
for i in {1..150}; do curl -fsS http://localhost:8081/api/menu >/dev/null || break; done
kubectl -n food-ordering set env deployment/backend DEMO_DELAY_MS-
kubectl -n food-ordering rollout status deployment/backend
```

Restart the backend port forward after rollout. Allow the five-minute window to clear before checking recovery. The original assignment is in QUESTION.md.

