Feature: gdk component deploy works

  @version(min='1.7.0')
  @change_cwd
  Scenario: deploy published component to thing group
    Given we have cli installed
    And we make directory helloworld
    And we run gdk component init -t HelloWorld -l python
    And command was successful
    And we verify gdk project files
    And change component name to com.example.PythonHelloWorld
    And change artifact uri for all platform from com.example.PythonHelloWorld to ${context.last_component}
    And we run gdk component build
    And command was successful
    And we run gdk component publish
    And command was successful
    And we add deploy config with target arn
    When we run gdk component deploy
    Then command was successful

  @version(min='1.7.0')
  @change_cwd
  Scenario: deploy with target arn argument
    Given we have cli installed
    And we make directory helloworld
    And we run gdk component init -t HelloWorld -l python
    And command was successful
    And we verify gdk project files
    And change component name to com.example.PythonHelloWorld
    And change artifact uri for all platform from com.example.PythonHelloWorld to ${context.last_component}
    And we run gdk component build
    And command was successful
    And we run gdk component publish
    And command was successful
    When we run gdk component deploy -t <target_arn>
    Then command was successful

  @version(min='1.7.0')
  @change_cwd
  Scenario: deploy with deployment name
    Given we have cli installed
    And we make directory helloworld
    And we run gdk component init -t HelloWorld -l python
    And command was successful
    And we verify gdk project files
    And change component name to com.example.PythonHelloWorld
    And change artifact uri for all platform from com.example.PythonHelloWorld to ${context.last_component}
    And we run gdk component build
    And command was successful
    And we run gdk component publish
    And command was successful
    And we add deploy config with target arn
    When we run gdk component deploy -n TestDeployment
    Then command was successful

  @version(min='1.7.0')
  @change_cwd
  Scenario: deploy fails without target arn
    Given we have cli installed
    And we make directory helloworld
    And we run gdk component init -t HelloWorld -l python
    And command was successful
    And we verify gdk project files
    And change component name to com.example.PythonHelloWorld
    And change artifact uri for all platform from com.example.PythonHelloWorld to ${context.last_component}
    And we run gdk component build
    And command was successful
    And we run gdk component publish
    And command was successful
    When we run gdk component deploy
    Then command was not successful

  @version(min='1.7.0')
  @change_cwd
  Scenario: deploy fails for unpublished component
    Given we have cli installed
    And we make directory helloworld
    And we run gdk component init -t HelloWorld -l python
    And command was successful
    And we verify gdk project files
    And change component name to com.example.PythonHelloWorld
    And we add deploy config with target arn
    When we run gdk component deploy
    Then command was not successful
