# Telemetry

Appier creates [OpenTelemetry](https://opentelemetry.io) spans for the requests it handles, the route handlers, the outbound calls made with `appier.http` and the background work, named and attributed according to the OpenTelemetry semantic conventions.

The spans are only created when the OpenTelemetry API is installed and only recorded once a tracer provider is set, so without them the app runs unchanged. The Sentry part of Appier Extras sets up a provider that sends the spans to Sentry, otherwise one can be set as in any OpenTelemetry setup:

```python
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

provider = TracerProvider(resource=Resource.create(appier.telemetry.resource(app)))
provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(provider)
```

The resource built by `appier.telemetry.resource()` identifies the app (service name, version, instance and host), using the `OTEL_SERVICE_NAME` setting or the base name of the app as the service name.

The traces of the callers are continued from their `traceparent` (or `sentry-trace`) headers, which can be disabled with the `TELEMETRY_CONTINUE` setting so that every request starts a new trace (to learn more read the [Configuration](configuration.md) guide):

```bash
TELEMETRY_CONTINUE=0 python hello.py
```

The outbound calls only send the `traceparent` and `tracestate` headers to the hosts set as targets (and their sub-domains), so that the trace identifiers never reach third parties:

```python
appier.telemetry.set_targets(["api.example.com"])
```

The URLs of the outbound calls are recorded without their path and with the values of their query string redacted, as both may contain secrets (eg: tokens).
