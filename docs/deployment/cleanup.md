# Resource cleanup

Only perform after capturing evidence and recording the demo. Download any reports needed for submission first. Verify the active profile and account, and delete only MissionHub resources, not shared Learner Lab infrastructure or LabRole.

1. Stop local application: `./scripts/stop.sh`.
2. In AWS Console (us-east-1), delete Lambda `missionhub-api` (including its Function URL).
3. Delete CloudFormation stack `missionhub-stack`; verify deletion completes. Check that `missionhub-missions`, `missionhub-robots` and `/aws/lambda/missionhub-api` are removed; manually delete remaining project-owned resources only if necessary and permitted.
4. In S3, empty and delete `missionhub-deployments-<account-id>` and `missionhub-results-<account-id>`. If versioning is enabled, remove all versions and delete markers as well.
5. Check AWS Console for any project-created resources left by earlier experiments. Do not delete unrelated resources or provided IAM roles. If permission is denied, record the exact error and end the lab.
6. End the Learner Lab session. Remove expired temporary credentials from your local profile when no longer required.
7. Optionally stop the experimental EMQX deployment and local containers (`docker compose stop`) when not in use. Do not delete local database volumes unless intentionally discarding local data.

Record screenshots or CLI output showing cleanup; ending a lab alone is not proof that every billable resource has been removed.
