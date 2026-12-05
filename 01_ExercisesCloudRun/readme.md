# Extra Exercises: Cloud Functions & Cloud Run on GCP [![Google Cloud](https://img.shields.io/badge/-Google%20Cloud-4285F4?logo=googlecloud&logoColor=white&labelColor=174EA6)](https://cloud.google.com/run)

This repository contains hands-on exercises for Cloud Functions and Cloud Run on Google Cloud Platform. The goal is to learn how to handle Cloud Storage events, call private services with authentication, and develop production-ready serverless functions.

- Professor: [Adriana Campos](https://github.com/AdrianaC304)


## 🔐 Your permissions: Editor

In this course your account has the **Editor** role in your project. Editor can create and deploy almost everything, but it **cannot change permissions (IAM)**. That is why in these exercises:

- Services and functions are **private**. You call them with **your own identity token**, or open them in the browser with `gcloud run services proxy`. You never use `--allow-unauthenticated` or *Allow public access*.
- You never run `add-iam-policy-binding`.
- Your functions and services run as the **Compute Engine default service account**: `PROJECT_NUMBER-compute@developer.gserviceaccount.com`.

### ✅ Prerequisites (done once per project by the teacher or the platform admin)

Some things need roles that an Editor cannot grant. An admin (Owner) must run this **once** in each student project:

```
PROJECT_ID=<STUDENT_PROJECT_ID>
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

**Students:** check that the prerequisites are done (Editor can read IAM, it just can't change it):

```
gcloud projects get-iam-policy $(gcloud config get-value project) \
  --flatten="bindings[].members" \
  --filter="bindings.members:-compute@developer.gserviceaccount.com" \
  --format="table(bindings.role)"
```

If you see `roles/editor` or the roles in the table above, you are ready.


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


## Exercise 1: Generate Random  Jokes

### 📌 Description

We will use a Cloud Function to generate random jokes. The function is **private**: only identities with permission to invoke it can call it. As an Editor, you can.


```
cd 01_ExercisesCloudRun/01_CloudFunctions
```

```
gcloud functions deploy random-joke \
  --gen2 \
  --runtime nodejs20 \
  --region $REGION \
  --entry-point randomJoke \
  --trigger-http \
  --no-allow-unauthenticated
```

Get the URL of the function:

```
URL=$(gcloud functions describe random-joke --gen2 --region $REGION --format='value(serviceConfig.uri)')
echo $URL
```

First, try to call it **without** a token. You get `403 Forbidden`: the function is private.

```
curl $URL
```

Now we are going to generate a token to test how to connect to it using authentication:

```
gcloud auth print-identity-token
```

- (Mac)

```
TOKEN=$(gcloud auth print-identity-token)
```

```
curl -H "Authorization: Bearer $TOKEN" $URL
```

- Windows
  
```
$TOKEN = gcloud auth print-identity-token
```

```
curl -H "Authorization: Bearer $TOKEN" <YOUR_CLOUD_FUNCTION_URL>
```

To see the joke **in the browser**, open a local proxy. It forwards your requests to the function with your identity:

```
gcloud run services proxy random-joke --region $REGION
```

Open `http://localhost:8080` and reload to get a new joke. Stop the proxy with `Ctrl+C`.

> 💡 Making the function public (*Allow public access*) needs permission to change IAM, which Editor doesn't have. Think about it: why is a private function with a token safer?

```
cd ../..
```

## Exercise 2: Copy Images Between Buckets

### 📌 Description

In this exercise, we will work from the GCP **interface**. The goal is that when an image is uploaded to a bucket, a Cloud Function copies the image from one bucket to another.

**Part A** works with Editor only: the function has an HTTP trigger and you call it after uploading the image. **Part B** turns it into an automatic Cloud Storage trigger, and needs the prerequisites.

### Buckets

You need to create **two buckets**. Bucket names are **global**: nobody else in the world can use the same name, so start them with your project ID:

- `<PROJECT_ID>-originals`
- `<PROJECT_ID>-thumbnails`

Both buckets should be regional and located in europe-west1.

### Part A: HTTP trigger (Editor only)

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

### Part B: Cloud Storage trigger (needs the prerequisites)

Edit the function and change the trigger:

- **Type:** Cloud Storage  
- **Event type:** `google.cloud.storage.object.v1.finalized`  
- **Bucket :** `<PROJECT_ID>-originals`  

You don't need to change the code: with this trigger, the event arrives with `bucket` and `name` at the root of the body, just like the JSON you sent with `curl` in part A.

Upload another image to the originals bucket: now it is copied **automatically**.

> 💡 If the interface asks you to grant roles to a service account and fails, the prerequisites are missing: an Editor cannot grant roles. The trigger needs Cloud Storage to publish events to Pub/Sub, and Eventarc to invoke your function.


## Exercise 3: Generate a Message

### 📌 Description

A Cloud Run service is **private by default**: only identities with permission to invoke it can call it. Making it public needs permission to change IAM, so here we call it with a token. Flask must listen on `0.0.0.0` and port `8080`.   It runs as a **serverless service** that scales automatically.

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

Your service runs as the **Compute default service account**, not as you. To read the table, that account needs **BigQuery Job User** and **BigQuery Data Viewer**, which are in the prerequisites. If `/users` returns an error 500 and the logs say `Access Denied`, the prerequisites are missing.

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

You can create the Pub/Sub topic yourself. Publishing to it from the service needs `roles/pubsub.publisher` for the Compute default service account (in the prerequisites).

| Database (BigQuery) | >> | API (Cloud Run) | >> | Event Generator | >> | Pub/Sub |


<img src="Image/what-is-cloud-run-sketch.webp" width="1500"/>

*Sketchnote by [Priyanka Vergadia](https://twitter.com/pvergadia).*

# Real-World Projects

Cloud Functions and Cloud Run are widely used in real-world projects. Beyond the Spotify example we have been working on, below we present two real use cases of these services.

***Use case 1:***

<img src="Image/Usecase1.png" width="1500"/>

***Use case 2:***

<img src="Image/Usecase2.png" width="1500"/>
