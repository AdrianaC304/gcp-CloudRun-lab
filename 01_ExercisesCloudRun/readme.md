# Extra Exercises: Cloud Functions & Cloud Run on GCP [![Google Cloud](https://img.shields.io/badge/-Google%20Cloud-4285F4?logo=googlecloud&logoColor=white&labelColor=174EA6)](https://cloud.google.com/run)

This repository contains hands-on exercises for Cloud Functions and Cloud Run on Google Cloud Platform. The goal is to learn how to handle Cloud Storage events, call private services with authentication, and develop production-ready serverless functions.

- Professor: [Adriana Campos](https://github.com/AdrianaC304)


## 🔐 Permissions

- Services and functions are **private**. You call them with **your own identity token**, or open them in the browser with `gcloud run services proxy`. We never use `--allow-unauthenticated` or *Allow public access*.
- Your functions and services do **not** run as you: they run as the **Compute Engine default service account**, `PROJECT_NUMBER-compute@developer.gserviceaccount.com`. In new projects this account has **no roles**, so it can't build images, read buckets or query BigQuery until you grant them.

### ✅ Setup: grant the roles once per project

Run this **once** in your project:

```
PROJECT_ID=$(gcloud config get-value project)
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
COMPUTE_SA="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

gcloud services enable compute.googleapis.com --project=$PROJECT_ID

for role in roles/cloudbuild.builds.builder roles/bigquery.jobUser roles/bigquery.dataViewer \
            roles/storage.objectAdmin roles/eventarc.eventReceiver roles/run.invoker roles/pubsub.publisher; do
  gcloud projects add-iam-policy-binding $PROJECT_ID --member="$COMPUTE_SA" --role=$role --condition=None --quiet
done

GCS_AGENT=$(gcloud storage service-agent --project=$PROJECT_ID | tr -d '[:space:]')
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:${GCS_AGENT}" \
  --role=roles/pubsub.publisher --condition=None --quiet
```

| Role (for the Compute default service account) | Needed for |
|---|---|
| `cloudbuild.builds.builder` | Building every function and image (all exercises) |
| `storage.objectAdmin` | Exercise 2: reading and copying images |
| `eventarc.eventReceiver` + `run.invoker`, and `pubsub.publisher` for the Cloud Storage agent | Exercise 2, part B: the Cloud Storage trigger |
| `bigquery.jobUser` + `bigquery.dataViewer` | Exercise 4: reading the clients table |
| `pubsub.publisher` | Exercise 4, optional part |

Check that the roles are there:

```
gcloud projects get-iam-policy $(gcloud config get-value project) \
  --flatten="bindings[].members" \
  --filter="bindings.members:-compute@developer.gserviceaccount.com" \
  --format="table(bindings.role)"
```

If you see the roles in the table above, you are ready.

> 💡 Granting project-wide roles to the default account is fine for a lab. In production, create **one service account per service** with only the permissions it needs, as we do in `02_Laboratory`.


## ⚙️ Before you start

Run all commands from the **root of the repository**.

```
gcloud config list
```

```
gcloud config set project <PROJECT_ID>
```

Save some variables to use in all the exercises:

```
export PROJECT_ID=$(gcloud config get-value project)
export REGION=europe-west1
export REPOSITORY=cloud-run-exercises
```

```
gcloud services enable cloudbuild.googleapis.com run.googleapis.com artifactregistry.googleapis.com \
  cloudfunctions.googleapis.com eventarc.googleapis.com compute.googleapis.com
```

Do not create a new repository if one already exists.

```
gcloud artifacts repositories create $REPOSITORY \
  --repository-format=docker \
  --location=$REGION
```


## Exercise 1: Versions and Revisions with a Random Jokes Function

### 📌 Description

A Cloud Run function returns a random joke. The function itself is simple: the goal of this exercise is to learn **how to work with versions**: deploy a new version without affecting users, test it privately, send it a small part of the traffic (canary), promote it, and roll back in seconds.

Every response tells you which version answered:

```json
{ "joke": "...", "version": "v1", "revision": "random-joke-v1", "totalJokes": 3 }
```

Key ideas:

| Concept | What it is |
|---|---|
| **Revision** | An immutable snapshot of your function: **code + configuration** (env vars, memory...). Every deploy or config change creates a new one. Old revisions are kept. |
| **Traffic** | Which revisions receive the requests of the main URL, and in which percentage. |
| **Tag** | A name for a revision (`canary`) that gives it its **own private URL**, even with 0% traffic. It must be at least 3 characters long. |

> 💡 Cloud Run functions **are** Cloud Run services. That's why we deploy with `gcloud run deploy --function`, which supports revisions and traffic, and why you see them in the console under **Cloud Run → Services → random-joke → Revisions**.

The function is **private**: you call it with your identity token.

```
cd 01_ExercisesCloudRun/01_CloudFunctions
```

> If you already have a `random-joke` function from a previous session, delete it first: `gcloud run services delete random-joke --region $REGION`

### Part 1: Deploy version v1

```
gcloud run deploy random-joke \
  --source . \
  --function randomJoke \
  --base-image nodejs22 \
  --region $REGION \
  --no-allow-unauthenticated \
  --revision-suffix v1 \
  --set-env-vars APP_VERSION=v1
```

- `--function randomJoke`: the entry point registered in `index.js`.
- `--revision-suffix v1`: names the revision `random-joke-v1` instead of a random name.
- `--set-env-vars APP_VERSION=v1`: the function returns this value in `version`.

Save the URL and a token:

- (Mac)

```
URL=$(gcloud run services describe random-joke --region $REGION --format='value(status.url)')
TOKEN=$(gcloud auth print-identity-token)
echo $URL
```

- Windows

```
$URL = gcloud run services describe random-joke --region $REGION --format='value(status.url)'
$TOKEN = gcloud auth print-identity-token
```

First, call it **without** a token. You get `403 Forbidden`: the function is private.

```
curl $URL
```

Now with the token:

```
curl -H "Authorization: Bearer $TOKEN" $URL
```

List the revisions. There is one, with 100% of the traffic:

```
gcloud run revisions list --service random-joke --region $REGION
```

### Part 2: A configuration change is also a new version

Change only an environment variable, without touching the code:

```
gcloud run services update random-joke \
  --region $REGION \
  --revision-suffix v1-1 \
  --update-env-vars APP_VERSION=v1.1
```

```
curl -H "Authorization: Bearer $TOKEN" $URL
gcloud run revisions list --service random-joke --region $REGION
```

Now there are **two revisions**. Both run the same container image; only the configuration is different. `random-joke-v1` still exists, but receives no traffic.

> ❓ Run the same command again with `--revision-suffix v1-1`. What happens, and why?

### Part 3: Deploy v2 without sending it any traffic

Open `index.js` and **add your own joke** to the `jokes` array. Then deploy it as v2 with `--no-traffic` and the tag `canary`:

```
gcloud run deploy random-joke \
  --source . \
  --function randomJoke \
  --base-image nodejs22 \
  --region $REGION \
  --no-allow-unauthenticated \
  --revision-suffix v2 \
  --update-env-vars APP_VERSION=v2 \
  --no-traffic \
  --tag canary
```

The main URL **still answers with v1.1**: your users don't see v2 yet.

```
curl -H "Authorization: Bearer $TOKEN" $URL
```

v2 has its own URL: the main URL with `canary---` in front.

- (Mac)

```
V2_URL=$(echo $URL | sed 's#https://#https://canary---#')
curl -H "Authorization: Bearer $TOKEN" $V2_URL
```

- Windows

```
$V2_URL = $URL -replace 'https://', 'https://canary---'
curl -H "Authorization: Bearer $TOKEN" $V2_URL
```

You should see `"version": "v2"` and `"totalJokes": 4`. This is how you test a new version in production **before** anybody uses it.

To see it in the browser, open a proxy to the tag. Use `http://localhost:8080` and stop it with `Ctrl+C`:

```
gcloud run services proxy random-joke --region $REGION --tag canary
```

### Part 4: Canary release, 20% of the traffic to v2

```
gcloud run services update-traffic random-joke --region $REGION --to-tags canary=20
```

Check the split:

```
gcloud run services describe random-joke --region $REGION --format='yaml(status.traffic)'
```

Call the main URL 10 times and count how many answers come from v2:

- (Mac)

```
for i in $(seq 1 10); do curl -s -H "Authorization: Bearer $TOKEN" $URL; echo; done
```

- Windows

```
1..10 | ForEach-Object { curl.exe -s -H "Authorization: Bearer $TOKEN" $URL; "" }
```

> 💡 In a real project, now you would watch the errors and latency of v2 in **Observability** before giving it more traffic.

### Part 5: Promote v2 to 100%

Everything looks good: send all the traffic to the latest revision.

```
gcloud run services update-traffic random-joke --region $REGION --to-latest
```

```
for i in $(seq 1 5); do curl -s -H "Authorization: Bearer $TOKEN" $URL; echo; done
```

### Part 6: Rollback

Imagine your joke broke something. Go back to v1.1:

```
gcloud run services update-traffic random-joke --region $REGION --to-revisions random-joke-v1-1=100
```

```
curl -H "Authorization: Bearer $TOKEN" $URL
```

The rollback takes **seconds**: nothing is built or deployed again, because the old revision still exists. v2 is still reachable on its tag URL so you can investigate it.

> ❓ Now the traffic is **pinned** to `random-joke-v1-1`. Change something and deploy a `v3` **without** `--no-traffic`. Does v3 receive traffic? Check it with `gcloud run revisions list` and explain why.

### Clean up

```
gcloud run services delete random-joke --region $REGION
```

```
cd ../..
```

## Exercise 2: Copy Images Between Buckets

### 📌 Description

In this exercise, we will work from the GCP **interface**. The goal is that when an image is uploaded to a bucket, a Cloud Function copies the image from one bucket to another.

**Part A**: the function has an HTTP trigger and you call it after uploading the image. **Part B** turns it into an automatic Cloud Storage trigger.

### Buckets

You need to create **two buckets**. Bucket names are **global**: nobody else in the world can use the same name, so start them with your project ID:

- `<PROJECT_ID>-originals`
- `<PROJECT_ID>-thumbnails`

Both buckets should be regional and located in europe-west1.

### Part A: HTTP trigger

Create a **Cloud Function** in the interface:

- Name: copyimage
- Region: europe-west1
- Type:  Node.js 22
- Trigger:
  - **Type:** HTTPS
  - **Authentication:** Require authentication
- Runtime environment variables:
  - `DEST_BUCKET` = `<PROJECT_ID>-thumbnails`
- Code:
  - Now you can copy the code `index.js` and put it in the interface, the entrypoint is copyImage. 
  - Copy the code in `package.json`.

Upload an image to the originals bucket, from the interface or with:

```
gcloud storage cp <YOUR_IMAGE>.jpg gs://${PROJECT_ID}-originals/
```

Call the function and tell it which file to copy:

```
URL=$(gcloud functions describe copyimage --gen2 --region $REGION --format='value(serviceConfig.uri)')
TOKEN=$(gcloud auth print-identity-token)

curl -X POST $URL \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"bucket\": \"${PROJECT_ID}-originals\", \"name\": \"<YOUR_IMAGE>.jpg\"}"
```

Check that the image is now in `<PROJECT_ID>-thumbnails`.

### Part B: Cloud Storage trigger

Edit the function and change the trigger:

- **Type:** Cloud Storage  
- **Event type:** `google.cloud.storage.object.v1.finalized`  
- **Bucket :** `<PROJECT_ID>-originals`  

You don't need to change the code: with this trigger, the event arrives with `bucket` and `name` at the root of the body, just like the JSON you sent with `curl` in part A.

Upload another image to the originals bucket: now it is copied **automatically**.

> 💡 The trigger needs Cloud Storage to publish events to Pub/Sub, and Eventarc to invoke your function. If it fails with a permissions error, check the roles in **🔐 Permissions → Setup**.


## Exercise 3: Generate a Message

### 📌 Description

A Cloud Run service is **private by default**: only identities with permission to invoke it can call it. We keep it private and call it with a token. Flask must listen on `0.0.0.0` and port `8080`.   It runs as a **serverless service** that scales automatically.

```
cd 01_ExercisesCloudRun/03_CloudRun
```

Build the Docker Image

```
gcloud builds submit --tag $REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/hello-flask:latest .
```

Confirm the Image was Created

```
gcloud artifacts docker images list $REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY
```

Deploy the Cloud Run Service

```
gcloud run deploy hello-flask \
  --image $REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/hello-flask:latest \
  --platform managed \
  --region $REGION \
  --no-allow-unauthenticated
```

Now we are going to generate a token to test how to connect to it using authentication:

```
URL=$(gcloud run services describe hello-flask --region $REGION --format='value(status.url)')
TOKEN=$(gcloud auth print-identity-token)
```

```
curl -H "Authorization: Bearer $TOKEN" $URL/
```

```
curl -H "Authorization: Bearer $TOKEN" $URL/health
```

```
curl -X POST $URL/echo \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"hello": "Cloud Run"}'
```

To open it in the browser: `gcloud run services proxy hello-flask --region $REGION` and go to `http://localhost:8080`.

```
cd ../..
```


## Exercise 4: Reading and Analyzing Users in BigQuery via Cloud Run

### 📌 Description

In this example, we will read data from a **BigQuery database** to see which users exist and what actions they perform.  

For this exercise, you have a file (`clients.csv`) with random client information. Using the **GCP Console**, go to BigQuery, create a **dataset** (for example `exercises`) and a **new table** (for example `clients`), and upload the `clients.csv` file into it with **schema auto-detect**.

The Cloud Run API provides:

- A list of existing users  
- A list of existing episodes  
- The source of truth for the generator

```
cd 01_ExercisesCloudRun/04_CloudRun
```

In `main.py`, replace `<PROJECT_ID>.<DATASET>.<TABLE_NAME_CLIENTS>` with your table, for example `my-project.exercises.clients`.

Build the Docker Image:

```
gcloud builds submit \
  --tag $REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/users-api:latest .
```

Deploy the Cloud Run Service:

```
gcloud run deploy users-api \
  --image $REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/users-api:latest \
  --platform managed \
  --region $REGION \
  --no-allow-unauthenticated
```

**Who reads BigQuery?**

Your service runs as the **Compute default service account**, not as you. To read the table, that account needs **BigQuery Job User** and **BigQuery Data Viewer**, which you granted in **🔐 Permissions → Setup**. If `/users` returns an error 500 and the logs say `Access Denied`, check those roles.

Access All Client Identifiers from the Terminal. Generate an identity token:

```
gcloud auth print-identity-token
```

```
URL=$(gcloud run services describe users-api --region $REGION --format='value(status.url)')
TOKEN=$(gcloud auth print-identity-token)
```

Call the Cloud Run API to get the list of users:

```
curl -H "Authorization: Bearer $TOKEN" $URL/users
```

FastAPI also generates interactive documentation. Open it with the proxy: `gcloud run services proxy users-api --region $REGION` and go to `http://localhost:8080/docs`.

***Optional:***

As an extra exercise within Exercise 4, you can implement the following architecture.   In this case, you need to **edit the `main.py` file** so that after reading from BigQuery, it inserts all user identifiers into a **Pub/Sub topic**. Additionally, you need to **modify the function deployment** to set up a **trigger** so that the Cloud Run service executes **every time a new client is inserted**.  

You can create the Pub/Sub topic yourself. Publishing to it from the service needs `roles/pubsub.publisher` for the Compute default service account (granted in **🔐 Permissions → Setup**).

| Database (BigQuery) | >> | API (Cloud Run) | >> | Event Generator | >> | Pub/Sub |



# Real-World Projects

Cloud Functions and Cloud Run are widely used in real-world projects. Beyond the Spotify example we have been working on, below we present two real use cases of these services.

***Use case 1:***

<img src="Image/Usecase1.png" width="1500"/>

***Use case 2:***

<img src="Image/Usecase2.png" width="1500"/>
