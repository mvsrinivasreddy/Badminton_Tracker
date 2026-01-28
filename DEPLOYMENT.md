# 🚀 Deploying Badminton App to Google Cloud Run

This guide will help you deploy the Badminton App to Google Cloud Run.

## 📋 Prerequisites

1. **Google Cloud Account**: You need a Google Cloud account with billing enabled
2. **Google Cloud CLI**: Install the [gcloud CLI](https://cloud.google.com/sdk/docs/install)
3. **Docker**: Install [Docker](https://docs.docker.com/get-docker/)
4. **Git**: Install [Git](https://git-scm.com/downloads)

## 🔧 Setup Steps

### 1. Install and Configure Google Cloud CLI

```bash
# Install gcloud CLI (if not already installed)
# Follow instructions at: https://cloud.google.com/sdk/docs/install

# Authenticate with Google Cloud
gcloud auth login

# Set up application default credentials
gcloud auth application-default login
```

### 2. Create a Google Cloud Project

```bash
# Create a new project (replace with your desired project ID)
gcloud projects create your-badminton-app-project

# Set the project as default
gcloud config set project your-badminton-app-project

# Enable required APIs
gcloud services enable cloudbuild.googleapis.com
gcloud services enable run.googleapis.com
gcloud services enable containerregistry.googleapis.com
```

### 3. Update Configuration

Edit the `deploy.sh` script and replace `your-project-id` with your actual project ID:

```bash
PROJECT_ID="your-badminton-app-project"  # Replace with your actual project ID
```

## 🚀 Deployment Methods

### Method 1: Using the Deployment Script (Recommended)

```bash
# Make the script executable
chmod +x deploy.sh

# Run the deployment
./deploy.sh
```

### Method 2: Manual Deployment

```bash
# Set your project ID
export PROJECT_ID="your-badminton-app-project"

# Build and push the Docker image
docker build -t gcr.io/$PROJECT_ID/badminton-app .
docker push gcr.io/$PROJECT_ID/badminton-app

# Deploy to Cloud Run
gcloud run deploy badminton-app \
    --image gcr.io/$PROJECT_ID/badminton-app \
    --platform managed \
    --region us-central1 \
    --allow-unauthenticated \
    --memory 512Mi \
    --cpu 1 \
    --max-instances 10 \
    --timeout 300 \
    --set-env-vars FLASK_ENV=production
```

### Method 3: Using Cloud Build (Automated)

```bash
# Submit build to Cloud Build
gcloud builds submit --config cloudbuild.yaml
```

## 🌐 Accessing Your App

After deployment, you'll get a URL like:
```
https://badminton-app-xxxxx-uc.a.run.app
```

## 📊 Configuration Options

### Environment Variables

You can set additional environment variables during deployment:

```bash
gcloud run deploy badminton-app \
    --image gcr.io/$PROJECT_ID/badminton-app \
    --set-env-vars FLASK_ENV=production,SECRET_KEY=your-secret-key
```

### Resource Allocation

- **Memory**: 512Mi (default), can be increased to 1Gi, 2Gi, 4Gi, 8Gi, 16Gi, or 32Gi
- **CPU**: 1 (default), can be increased to 2, 4, or 8
- **Max Instances**: 10 (default), can be increased based on your needs

### Scaling

Cloud Run automatically scales to zero when not in use and scales up based on traffic. You can configure:

- **Min Instances**: Keep at least X instances running
- **Max Instances**: Limit the maximum number of instances
- **Concurrency**: Number of requests per instance

## 🔄 Updating the App

To update your app, simply run the deployment script again:

```bash
./deploy.sh
```

Or manually:

```bash
docker build -t gcr.io/$PROJECT_ID/badminton-app .
docker push gcr.io/$PROJECT_ID/badminton-app
gcloud run deploy badminton-app --image gcr.io/$PROJECT_ID/badminton-app
```

## 💰 Cost Estimation

Cloud Run pricing is based on:
- **CPU and Memory**: Charged per 100ms of request time
- **Requests**: $0.40 per million requests
- **Network**: Standard egress charges

For a typical badminton app with moderate usage:
- **Estimated cost**: $5-20/month
- **Free tier**: 2 million requests, 360,000 vCPU-seconds, 180,000 GiB-seconds per month

## 🔒 Security Considerations

1. **HTTPS**: Cloud Run automatically provides HTTPS
2. **Authentication**: Consider adding authentication for admin functions
3. **Database**: For production, consider using Cloud SQL instead of SQLite
4. **Secrets**: Use Google Secret Manager for sensitive data

## 🐛 Troubleshooting

### Common Issues

1. **Build fails**: Check Dockerfile and requirements.txt
2. **App doesn't start**: Check logs with `gcloud run services logs read badminton-app`
3. **Database issues**: Ensure SQLite file is writable
4. **Memory issues**: Increase memory allocation

### Viewing Logs

```bash
# View recent logs
gcloud run services logs read badminton-app

# Follow logs in real-time
gcloud run services logs tail badminton-app
```

### Checking Service Status

```bash
# Get service details
gcloud run services describe badminton-app

# List all services
gcloud run services list
```

## 📞 Support

If you encounter issues:
1. Check the [Cloud Run documentation](https://cloud.google.com/run/docs)
2. Review the [Cloud Run troubleshooting guide](https://cloud.google.com/run/docs/troubleshooting)
3. Check the app logs for specific error messages

## 🎉 Next Steps

After successful deployment:
1. Visit your app URL
2. Register the first user (they'll become admin automatically)
3. Start using the badminton app!
4. Consider setting up a custom domain
5. Set up monitoring and alerts 