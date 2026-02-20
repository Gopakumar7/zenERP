# EC2 Windows Deployment Guide

Since you already have Docker configuration, deploying to EC2 Windows is straightforward.

## 1. EC2 Instance Setup
- **AMI**: Select "Windows Server 2022 Base" (or 2019/2025).
- **Instance Type**: Minimum `t3.medium` (4GB RAM) is recommended to run Docker comfortably.
- **Security Group**:
  - Add an **Inbound Rule**:
    - **Type**: Custom TCP
    - **Port Range**: `8000`
    - **Source**: `0.0.0.0/0` (or your specific IP for security)

## 2. Install Docker on EC2
Once connected to your EC2 via RDP:
1. Download and install [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/).
2. **Important**: After installation, ensure it is set to "Linux Containers" mode (this is the default, but worth checking).
3. Restart the instance if prompted.

## 3. Transfer Code to EC2
You can use any of these methods:
- **Git**: Install Git on EC2 and `git clone` your repository.
- **Zip Application**: Since you have `ERP-Modules.zip`, you can copy it to the EC2 via RDP (Copy-Paste) and extract it.

## 4. Launch the ERP
Open PowerShell in your project folder on EC2:

```powershell
# 1. Start containers
docker compose up -d

# 2. Run migrations (only needed if it's a fresh DB)
docker compose exec web python src/manage.py migrate

# 3. Create superuser
docker compose exec web python src/manage.py createsuperuser
```

## 5. Accessing Globally
Once the containers are running, you can access your ERP from any browser using the EC2 Public IP:
`http://[YOUR-EC2-PUBLIC-IP]:8000`

---

> [!TIP]
> **Production Note**: For a production environment, you should eventually:
> 1. Use an Nginx or Apache container as a reverse proxy.
> 2. Use a managed RDS instance for PostgreSQL instead of a container for better reliability.
> 3. Disable `DEBUG=True` in `docker-compose.yml`.
