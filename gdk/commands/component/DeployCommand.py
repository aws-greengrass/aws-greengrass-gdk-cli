import logging
from botocore.exceptions import ClientError
from gdk.commands.Command import Command
from gdk.commands.component.config.ComponentDeployConfiguration import ComponentDeployConfiguration
from gdk.aws_clients.Greengrassv2Client import Greengrassv2Client


class DeployCommand(Command):
    """Command handler for 'gdk component deploy'."""

    def __init__(self, command_args: dict) -> None:
        super().__init__(command_args, "deploy")
        self.project_config = ComponentDeployConfiguration(command_args)
        self.greengrass_client = Greengrassv2Client(self.project_config.region)

    def run(self) -> None:
        """Execute the deployment workflow."""
        try:
            logging.info(
                "Deploying component '%s' version '%s' to target '%s'",
                self.project_config.component_name,
                self.project_config.component_version,
                self.project_config.target_arn,
            )

            self._validate_component_published()
            response = self._create_deployment()
            self._log_success(response)

        except ClientError as e:
            self._handle_client_error(e)
            raise
        except ValueError as e:
            logging.error("Configuration error: %s", str(e))
            raise
        except Exception as e:
            logging.error(
                "Failed to deploy component '%s' version '%s' to target '%s'.",
                self.project_config.component_name,
                self.project_config.component_version,
                self.project_config.target_arn,
            )
            raise

    def _validate_component_published(self) -> None:
        """Verify the component version exists in the account."""
        component_version_arn = self._get_component_version_arn()
        if not self.greengrass_client.component_version_exists(component_version_arn):
            raise ValueError(
                f"Component version '{self.project_config.component_version}' not found. "
                "Run 'gdk component publish' first."
            )
        logging.debug("Component version verified: %s", component_version_arn)

    def _get_component_version_arn(self) -> str:
        """Construct the full component version ARN."""
        config = self.project_config
        partition = config._get_aws_partition()
        return (
            f"arn:{partition}:greengrass:{config.region}:{config.account_num}:"
            f"components:{config.component_name}:versions:{config.component_version}"
        )

    def _create_deployment(self) -> dict:
        """Create the deployment and return the response."""
        config = self.project_config
        return self.greengrass_client.create_deployment(
            target_arn=config.target_arn,
            component_name=config.component_name,
            component_version=config.component_version,
            deployment_name=config.deployment_name,
            deployment_policies=config.deployment_policies,
        )

    def _log_success(self, response: dict) -> None:
        """Log successful deployment details."""
        deployment_id = response.get("deploymentId", "unknown")
        logging.info("Deployment created successfully. Deployment ID: %s", deployment_id)

    def _handle_client_error(self, error: ClientError) -> None:
        """Handle AWS API errors with appropriate messages."""
        error_code = error.response.get("Error", {}).get("Code", "")
        error_message = error.response.get("Error", {}).get("Message", str(error))

        if error_code == "ResourceNotFoundException":
            logging.error(
                "Target '%s' not found. Verify the thing or thing group exists.",
                self.project_config.target_arn,
            )
        elif error_code == "AccessDeniedException":
            logging.error(
                "Permission denied. Ensure IAM role has greengrass:CreateDeployment permission."
            )
        else:
            logging.error("Deployment failed: %s", error_message)
