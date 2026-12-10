# Testing and evidence index

Final validation: 10 December 2026, AWS Learner Lab, us-east-1. Backend: 48 tests passed; Ruff passed. The operator confirmed collection of all listed evidence.

| Category | Scenario | Expected / reported outcome |
|---|---|---|
| Functional | Create, assign, execute, finish simulated inspection; generate and download report | Completed at 100%; JSON stored in S3 |
| Persistence | Stop and restart local application while AWS remains active | Completed mission remains available |
| Security | Unsigned Function URL request; invalid completed-to-running transition | Rejected (expected 403 and 409 respectively; see raw logs) |
| Security | S3 public access, default encryption, Function URL IAM | Private bucket, SSE-S3, AWS_IAM configuration |
| Recovery | Suspend/resume ROS 2 process | Heartbeat timeout marks robot offline; resumes online |
| Recovery | Suspend/resume local proxy | curl timeout followed by successful health request |

Recovery is limited to temporary local process interruption; no claim of AWS outage recovery or active mission recovery. Verify recorded status codes and before/after JSON in the evidence before submission.

## Evidence files
- [backend-lint.txt](evidence/backend-lint.txt)
- [backend-tests.txt](evidence/backend-tests.txt)
- [DT-01-lambda-overview.png](evidence/deployment/DT-01-lambda-overview.png)
- [DT-02-lambda-configuration.png](evidence/deployment/DT-02-lambda-configuration.png)
- [DT-03-dynamodb-tables.png](evidence/deployment/DT-03-dynamodb-tables.png)
- [DT-04-dynamodb-mission-data.png](evidence/deployment/DT-04-dynamodb-mission-data.png)
- [DT-05-dynamodb-robot-data.png](evidence/deployment/DT-05-dynamodb-robot-data.png)
- [DT-06-s3-buckets.png](evidence/deployment/DT-06-s3-buckets.png)
- [DT-07-cloudwatch-logs.png](evidence/deployment/DT-07-cloudwatch-logs.png)
- [DT-08-cloudformation-stacks.png](evidence/deployment/DT-08-cloudformation-stacks.png)
- [api-health.json](evidence/functional/api-health.json)
- [api-missions.json](evidence/functional/api-missions.json)
- [api-readiness.json](evidence/functional/api-readiness.json)
- [api-robots.json](evidence/functional/api-robots.json)
- [FT-01-dashboard-overview.png](evidence/functional/FT-01-dashboard-overview.png)
- [FT-02-mission-creation.png](evidence/functional/FT-02-mission-creation.png)
- [FT-03-mission-pending.png](evidence/functional/FT-03-mission-pending.png)
- [FT-04-mission-assignment.png](evidence/functional/FT-04-mission-assignment.png)
- [FT-05-mission-running.png](evidence/functional/FT-05-mission-running.png)
- [FT-06-mission-completed.png](evidence/functional/FT-06-mission-completed.png)
- [FT-07-mission-result.png](evidence/functional/FT-07-mission-result.png)
- [FT-08-report-generated.png](evidence/functional/FT-08-report-generated.png)
- [FT-09-report-download.png](evidence/functional/FT-09-report-download.png)
- [FT-10-s3-storage.png](evidence/functional/FT-10-s3-storage.png)
- [after-restart.json](evidence/persistence/after-restart.json)
- [before-restart.json](evidence/persistence/before-restart.json)
- [PT-01-before-restart.png](evidence/persistence/PT-01-before-restart.png)
- [PT-02-services-stopped.png](evidence/persistence/PT-02-services-stopped.png)
- [PT-03-after-restart.png](evidence/persistence/PT-03-after-restart.png)
- [FR-00-normal-condition.png](evidence/recovery/FR-00-normal-condition.png)
- [FR-01-robot-offline.png](evidence/recovery/FR-01-robot-offline.png)
- [FR-02-robot-recovered.png](evidence/recovery/FR-02-robot-recovered.png)
- [FR-03-api-timeout.png](evidence/recovery/FR-03-api-timeout.png)
- [FR-03-api-timeout.txt](evidence/recovery/FR-03-api-timeout.txt)
- [FR-04-api-recovered.png](evidence/recovery/FR-04-api-recovered.png)
- [FR-04-api-recovered.txt](evidence/recovery/FR-04-api-recovered.txt)
- [ST-01-unauthorized-access.png](evidence/security/ST-01-unauthorized-access.png)
- [ST-01-unauthorized-access.txt](evidence/security/ST-01-unauthorized-access.txt)
- [ST-02-invalid-transition.png](evidence/security/ST-02-invalid-transition.png)
- [ST-02-invalid-transition.txt](evidence/security/ST-02-invalid-transition.txt)
- [ST-03-s3-block-public-access.png](evidence/security/ST-03-s3-block-public-access.png)
- [ST-04-s3-encryption.png](evidence/security/ST-04-s3-encryption.png)
- [ST-05-lambda-iam-authentication.png](evidence/security/ST-05-lambda-iam-authentication.png)
