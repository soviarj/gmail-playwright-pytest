Feature: Gmail API via OAuth

  Scenario: Login, send email, verify delivery and logout
    Given I have an APIRequestContext
    When I login via OAuth
    And I send an email
    Then the email exists in the sent folder
    And I logout by revoking access token
