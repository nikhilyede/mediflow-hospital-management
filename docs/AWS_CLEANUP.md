# AWS Cleanup and Cost Control

This guide explains how to retire the MediFlow AWS environment safely.

## Important warning

Terraform currently uses `skip_final_snapshot = true` and RDS deletion protection is disabled. Destroying the database without a separate snapshot can permanently delete its data.

Do not perform cleanup while the application is still needed.

## 1. Confirm AWS identity and region

```bash
aws sts get-caller-identity
aws configure get region
```

## 2. Create an RDS snapshot before destruction

```bash
aws rds create-db-snapshot --db-instance-identifier mediflow-postgres --db-snapshot-identifier mediflow-before-destroy-YYYYMMDD-HHMM
```

Replace the snapshot identifier with a unique name. Wait until the snapshot status is `available`:

```bash
aws rds describe-db-snapshots --db-instance-identifier mediflow-postgres --query "DBSnapshots[*].[DBSnapshotIdentifier,Status]" --output table
```

Do not continue until the snapshot is available and verified.

## 3. Review Terraform destruction plan

```bash
terraform -chdir=terraform plan -destroy
```

Review every resource that will be removed. Confirm the RDS snapshot exists and that you have preserved any required data and configuration.

## 4. Destroy infrastructure only when ready

```bash
terraform -chdir=terraform destroy
```

Terraform may remove EKS, EC2 worker nodes, RDS, networking resources, security groups, load balancers, and ECR resources. The ECR repository is configured with force deletion, so stored images may also be deleted.

Read the Terraform confirmation prompt carefully. Do not approve destruction if you are uncertain.

## 5. Verify remaining AWS resources

Check the AWS console and relevant service inventories for resources that may remain and continue to incur charges.

Remember to review snapshots, ECR images, load balancers, and any separately created resources.

## 6. Important reminders

- A Terraform destroy is not a database backup.
- Keep the verified RDS snapshot until data recovery is no longer required.
- Never commit `terraform.tfvars`, credentials, state files, or database passwords.
- Removing infrastructure does not automatically remove local repository files.
