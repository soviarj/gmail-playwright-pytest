Feature: Gmail API via OAuth

  Scenario: Login, send email, logout
    Given I have an APIRequestContext
    When I login via OAuth
    And I send an email
    Then I logout by revoking access token