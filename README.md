# Kubernetes hazi feladat

## 1. Alkalmazas

- nginx-frontend: HTML oldal kiszolgalasa, /api es /health tovabbitasa a backendnek. Konfiguracio es HTML ConfigMap-bol.
- python-backend: Flask app, vegpontok: /api/message, /api/info, /api/compute?seconds=x , /health.
- python-load-generator: ugyanaz az image APP_MODE=load-generator modban, a backend Service-t terheli.

## 2. Architektura

```
kliens -> nginx-frontend (NodePort 30198) -> python-backend Service (ClusterIP 47261) -> python-backend podok (2-5, HPA)
python-load-generator -> python-backend Service
```

Minden az y76x67 namespace-ben fut.

## 3. Docker image

```
docker build -t 03vmate/python-homework:2.1 container/
docker push 03vmate/python-homework:2.1
```

Verziok: 1.0, 2.0 (uj uzenet, VERSION valtozo nem frissult, 1.0-t jelez), 2.1 (VERSION javitva, 2.0-t jelez).

## 4. Deploy

```
kubectl create namespace y76x67
kubectl apply -f kubernetes/
```

![](images/01-frontend.png)

![](images/02-api-message.png)

## 5. Load generator

A parameterek a load-generator-config ConfigMap-bol, envFrom-mal kerulnek atadasra:

- BACKEND_URL: http://python-backend:47261
- REQUEST_INTERVAL: varakozas a keresek kozott (s)
- COMPUTE_DURATION: az /api/compute seconds parametere
- CONCURRENT_REQUESTS: parhuzamos keresek szama

ConfigMap modositasa utan a deployment ujrainditasa szukseges:

```
kubectl rollout restart deployment/python-load-generator -n y76x67
```

Kiserletek (interval / duration / concurrency):

- alacsony: 10 / 1 / 1
- kozepes: 2 / 2 / 1
- magas: 1 / 10 / 10

![](images/06-low-load.png)

![](images/07-medium-load.png)

![](images/08-high-load.png)

## 6. Eroforrasok

Request / limit:

- python-backend: CPU 100m / 500m, memoria 128Mi / 256Mi
- nginx-frontend: CPU 50m / 250m, memoria 64Mi / 128Mi
- python-load-generator: CPU 50m / 200m, memoria 64Mi / 128Mi

1. Mi a kulonbseg a CPU request es a CPU limit kozott?
   A request a kontenernek garantalt CPU, a pod ez alapjan kerul utemezesre egy node-ra. A limit a felhasznalhato maximum.

2. Mi tortenik, ha a kontener tobb CPU-t hasznalna a limitnel?
   Kontener CPU throttling: lassabban fut / korlatozva van az eroforras, de nem all le.

3. Mi tortenik, ha a kontener tullepi a memoria limitet?
   A kontener leallitasra kerul (OOMKilled), majd ujraindul.

4. Miert fontos a CPU request a HPA szamara?
   A HPA a kihasznaltsagot a CPU request szazalekaban szamolja. Request nelkul nincs mihez viszonyitani, a HPA nem mukodik.

5. Melyik komponens hasznalja a legtobb CPU-t magas terhelesnel?
   python-backend: podonkent kb. 460m, a 500m limit kozeleben.

## 7. HPA

python-hpa (kubernetes/python-hpa.yaml): python-backend, 2-5 replika, 50% CPU, autoscaling/v2.

```
kihasznaltsag = CPU hasznalat / CPU request
kivant replika = ceil(aktualis replika * kihasznaltsag / 50%), 2 es 5 koze korlatozva
```

Scale down 5 perces ablak utan tortenik.

- 07: kozepes terheles, 2 -> 5 replika
- 08: 462%, 5 replika marad (max.)
- 10: alacsony terheles, 5 -> 2 replika

![](images/10-scale-down.png)

## 8. Fault tolerance

Backend pod torlese:

```
$ kubectl get pods -n y76x67
NAME                                     READY   STATUS    RESTARTS   AGE
nginx-frontend-5bb5955465-zscmq          1/1     Running   0          40m
python-backend-7cd7886d87-24jxk          1/1     Running   0          74s
python-backend-7cd7886d87-fwz6z          1/1     Running   0          39m
python-backend-7cd7886d87-kzb48          1/1     Running   0          39m
python-load-generator-5bd99cb86b-kmjfp   1/1     Running   0          2m43s
$ kubectl delete pod python-backend-7cd7886d87-24jxk -n y76x67
pod "python-backend-7cd7886d87-24jxk" deleted
$ kubectl get pods -n y76x67
NAME                                     READY   STATUS              RESTARTS   AGE
nginx-frontend-5bb5955465-zscmq          1/1     Running             0          41m
python-backend-7cd7886d87-fwz6z          1/1     Running             0          40m
python-backend-7cd7886d87-kzb48          1/1     Running             0          40m
python-backend-7cd7886d87-wq9dv          0/1     ContainerCreating   0          3s
python-load-generator-5bd99cb86b-kmjfp   1/1     Running             0          3m8s
$ kubectl get pods -n y76x67
NAME                                     READY   STATUS    RESTARTS   AGE
nginx-frontend-5bb5955465-zscmq          1/1     Running   0          41m
python-backend-7cd7886d87-fwz6z          1/1     Running   0          40m
python-backend-7cd7886d87-kzb48          1/1     Running   0          40m
python-backend-7cd7886d87-wq9dv          1/1     Running   0          7s
python-load-generator-5bd99cb86b-kmjfp   1/1     Running   0          3m12s
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-wq9dv","version":"1.0"}
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-kzb48","version":"1.0"}
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-kzb48","version":"1.0"}
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-wq9dv","version":"1.0"}
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-wq9dv","version":"1.0"}
$ curl http://10.254.0.141:30198/api/info
{"hostname":"python-backend-7cd7886d87-kzb48","version":"1.0"}
```

Nginx pod torlese:

```
$ kubectl delete pod nginx-frontend-5bb5955465-zscmq -n y76x67
pod "nginx-frontend-5bb5955465-zscmq" deleted
$ curl http://10.254.0.141:30198/api/message
curl: (7) Failed to connect to 10.254.0.141 port 30198 after 0 ms: Connection refused
$ curl http://10.254.0.141:30198/api/message
{"application":"Kubernetes homework","message":"Hello from Python!"}
$ kubectl get pods -n y76x67
NAME                                     READY   STATUS    RESTARTS   AGE
nginx-frontend-5bb5955465-ghsxs          1/1     Running   0          11s
python-backend-7cd7886d87-fwz6z          1/1     Running   0          41m
python-backend-7cd7886d87-kzb48          1/1     Running   0          41m
python-backend-7cd7886d87-wq9dv          1/1     Running   0          72s
python-load-generator-5bd99cb86b-kmjfp   1/1     Running   0          4m17s
```

1. Mi a Deployment szerepe?
   A kivant allapot (image, replikaszam) leirasa, frissitesek kezelese ReplicaSet-eken keresztul.

2. Mi a ReplicaSet szerepe?
   Adott szamu azonos pod futtatasa, hiany eseten uj pod letrehozasa.

3. Mi a Service szerepe?
   Allando DNS nev es IP a podok elott, terheleselosztas a podok kozott.

4. Miert nem all le az alkalmazas egy pod torlesekor?
   A ReplicaSet uj podot hoz letre, kozben a Service a tobbi podra iranyit.

5. Mi tortenik a HPA replikaszammal pod torlesekor?
   Nem valtozik (3 elotte es utana), a hianyzo pod potlasra kerul.

## 9. Helm

Chart: helm/webapp (nev: y76x67hw). Minden beallitas a values.yaml-ban talalhato.

```
./deploy.sh
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace y76x67
helm list -n y76x67
helm status webapp -n y76x67
helm get values webapp -n y76x67 --all
helm uninstall webapp -n y76x67
```

A deploy.sh telepit ha a release nem letezik, kulonben frissit.

- A replicas csak telepiteskor kerul beallitasra, kulonben a frissites utkozik a HPA-val.
- ConfigMap valtozasakor a podok ujraindulnak.

Uninstall utan a chart altal letrehozott osszes eroforras torlesre kerul. A namespace megmarad, mivel nem a chart hozta letre.

```
$ helm uninstall webapp -n y76x67
release "webapp" uninstalled
$ kubectl get all -n y76x67
No resources found in y76x67 namespace.
$ kubectl get namespace y76x67
NAME     STATUS   AGE
y76x67   Active   67m
```

![](images/11-helm-history.png)

## 10. Teszteredmenyek

![](images/03-api-info-hostnames.png)

![](images/04-api-compute.png)

Rolling update (1.0 -> 2.1):

```
$ kubectl set image deployment/python-backend python-backend=03vmate/python-homework:2.1 -n y76x67
deployment.apps/python-backend image updated
$ kubectl rollout status deployment/python-backend -n y76x67
Waiting for deployment "python-backend" rollout to finish: 2 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 2 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 2 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 2 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 3 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 3 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 3 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 3 out of 4 new replicas have been updated...
Waiting for deployment "python-backend" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "python-backend" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "python-backend" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "python-backend" rollout to finish: 3 of 4 updated replicas are available...
deployment "python-backend" successfully rolled out
```

/api/info masodpercenkent a rollout alatt:

```
$ for i in $(seq 120); do curl -s http://10.254.0.141:30198/api/info; sleep 1; done
...
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-zl6sb","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-zl6sb","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-zl6sb","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-zl6sb","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-7d8f8ff765-5w2fx","version":"2.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-sfbmp","version":"1.0"}
{"hostname":"python-backend-7d8f8ff765-gqm82","version":"2.0"}
{"hostname":"python-backend-64dbb7ddbd-8qlwq","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-8qlwq","version":"1.0"}
{"hostname":"python-backend-64dbb7ddbd-8qlwq","version":"1.0"}
{"hostname":"python-backend-7d8f8ff765-gqm82","version":"2.0"}
{"hostname":"python-backend-7d8f8ff765-5w2fx","version":"2.0"}
{"hostname":"python-backend-7d8f8ff765-2bkch","version":"2.0"}
{"hostname":"python-backend-7d8f8ff765-2bkch","version":"2.0"}
{"hostname":"python-backend-7d8f8ff765-5w2fx","version":"2.0"}
{"hostname":"python-backend-7d8f8ff765-5w2fx","version":"2.0"}
...
```

Nginx HTML modositasa (ConfigMap):

```
$ nano helm/webapp/templates/nginx-configmap.yaml   # <h1>Kubernetes homework v2</h1>
$ nano nginx/index.html                             # ugyanaz a modositas
$ ./deploy.sh
$ curl http://10.254.0.141:30198/
```

A ConfigMap valtozasakor az nginx pod ujraindul, az uj HTML kerul kiszolgalasra.
