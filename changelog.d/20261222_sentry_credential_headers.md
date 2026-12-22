### Security

- Stopped sending request credentials to Sentry. Error events carried cookies,
  bearer tokens and gateway identity headers in stack frame variables and
  request headers.
- Stopped sending the caller's user ID to Sentry in MITx Online request URLs.
