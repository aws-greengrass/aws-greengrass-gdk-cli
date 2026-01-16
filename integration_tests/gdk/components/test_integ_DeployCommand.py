"""Integration tests for the deploy command CLI dispatch."""
import pytest
import gdk.CLIParser as CLIParser
import gdk.common.parse_args_actions as parse_args_actions


class TestDeployCommandCLI:
    """Integration tests for gdk component deploy CLI."""

    def test_deploy_command_dispatch(self, mocker):
        """Test that gdk component deploy dispatches to deploy function."""
        mock_deploy = mocker.patch("gdk.commands.component.component.deploy", return_value=None)
        parse_args_actions.run_command(CLIParser.cli_parser.parse_args(["component", "deploy", "-d"]))
        assert mock_deploy.called

    def test_deploy_argument_parsing_target_arn(self, mocker):
        """Test that --target-arn argument is parsed correctly."""
        mocker.patch("gdk.commands.component.component.deploy", return_value=None)
        args = CLIParser.cli_parser.parse_args([
            "component", "deploy",
            "--target-arn", "arn:aws:iot:us-west-2:123456789012:thing/MyThing"
        ])
        assert args.target_arn == "arn:aws:iot:us-west-2:123456789012:thing/MyThing"

    def test_deploy_argument_parsing_deployment_name(self, mocker):
        """Test that --deployment-name argument is parsed correctly."""
        mocker.patch("gdk.commands.component.component.deploy", return_value=None)
        args = CLIParser.cli_parser.parse_args([
            "component", "deploy",
            "--deployment-name", "TestDeployment"
        ])
        assert args.deployment_name == "TestDeployment"

    def test_deploy_argument_parsing_component_version(self, mocker):
        """Test that --component-version argument is parsed correctly."""
        mocker.patch("gdk.commands.component.component.deploy", return_value=None)
        args = CLIParser.cli_parser.parse_args([
            "component", "deploy",
            "--component-version", "1.0.0"
        ])
        assert args.component_version == "1.0.0"

    def test_deploy_short_args(self, mocker):
        """Test that short argument forms work."""
        mocker.patch("gdk.commands.component.component.deploy", return_value=None)
        args = CLIParser.cli_parser.parse_args([
            "component", "deploy",
            "-t", "arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup",
            "-n", "ShortNameDeploy"
        ])
        assert args.target_arn == "arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup"
        assert args.deployment_name == "ShortNameDeploy"
