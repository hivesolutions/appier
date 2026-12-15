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

The `opentelemetry-api` package is enough to create the spans, the `opentelemetry-sdk` package is only required to record and export them:

```bash
pip install opentelemetry-api opentelemetry-sdk
```

The resource built by `appier.telemetry.resource()` identifies the app (service name, version, instance and host), using the `OTEL_SERVICE_NAME` setting or the base name of the app as the service name.

## Spans

Each span is named after the operation it represents and carries the attributes defined by the semantic conventions, omitting the ones whose value is unknown.

### Requests

Every request is handled under a server span named after its method (eg: `GET`) and updated to include the matched route template once the route is known (eg: `GET /hello/<int:id>`), so that the span names keep a low cardinality. Requests without a matched route keep only the method name (or `HTTP` for methods outside the standard list, with the original method recorded in `http.request.method_original`).

The span records the request method, path, scheme, server address and port (taken from the `X-Forwarded-Host` or `Host` headers, falling back to the server environment), client address, user agent and body size at its start, and the route, response status code and response body size once the response is known.

### Route handlers

The execution of each route handler is represented by an internal child span named after the fully qualified callable (eg: `hello.HelloApp.hello`), with the same name set in the `code.function.name` attribute. Asynchronous handlers create the span with the caller context captured when the handler is scheduled, so that the span is linked to the request even when the handler runs after it has finished.

### Outbound calls

Outbound calls made with `appier.http` run under a client span named after the method (eg: `GET`), recording the method, URL, server address and port at its start and the response status code at its end. Only the trace context headers are propagated (see [Trace context propagation](#trace-context-propagation)).

The recorded URL drops the path and the user information, and redacts the values of the query string while keeping the names of the parameters that are simple (eg: `https://api.example.com?key=REDACTED`), as both the path and the query string may contain secrets (eg: tokens). Query string parts that are not simple `key=value` pairs or whose key contains encoded characters are replaced as a whole by `REDACTED`.

### Background work

Work inserted in an `ExecutionThread` runs under an internal span named after the job callable (eg: `hello.HelloApp.sync`), continuing the trace of the code that inserted it, unless it was inserted with root set so that it starts a new trace. Cron jobs run by a `CronScheduler` always start a new trace per run, as each run is an independent execution.

## Errors

A span is marked as failed for an exception that escapes its handling, recording the exception as an event, setting the status to error with the exception message as description and setting the error type to the fully qualified class of the exception (eg: `appier.exceptions.OperationalError`). When there is no exception to derive the type from (eg: an HTTP status code), the code is used as the error type, or `_OTHER` when no value is available.

Server spans are marked as failed for exceptions that escape the request handling (including serialization) and for responses with a status code of `500` or above, while responses with a `4xx` status code are not considered failures of the server. Client spans are marked as failed for exceptions raised by the request and for responses with a status code of `400` or above.

## Trace context propagation

The traces of the callers are continued from their `traceparent` (and `tracestate`) headers, following the [W3C Trace Context](https://www.w3.org/TR/trace-context/) specification. In the absence of a `traceparent` header, the `sentry-trace` header is converted into one, treating the sampled flag (`-1`) as sampled and a missing or not sampled flag (`-0`) as not sampled. Invalid trace headers are ignored and a new trace is started.

The continuation of the callers' traces can be disabled with the `TELEMETRY_CONTINUE` setting so that every request starts a new trace, even when the request is handled inside an already active span:

```bash
TELEMETRY_CONTINUE=0 python hello.py
```

The outbound calls only send the `traceparent` and `tracestate` headers to the hosts set as targets (and their sub-domains), so that the trace identifiers never reach third parties:

```python
appier.telemetry.set_targets(["api.example.com"])
```

Targets are matched case-insensitively against the host of the request and only as exact hosts or as sub-domains (eg: `api.example.com` and `cdn.api.example.com` match, while `api.example.com.other.com` does not). When an outbound request is redirected to a host that is not a target, the trace context headers are removed from the redirected request.

## Resource

The `appier.telemetry.resource()` function builds the resource attributes of the app, leaving out the ones whose value is not defined:

* `service.name` - the `OTEL_SERVICE_NAME` setting or the base name of the app
* `service.version` - the version of the app
* `service.instance.id` - the unique identifier of the app instance
* `deployment.environment.name` - the environment instance of the app (eg: `production`)
* `host.name` - the host name of the app
* `process.pid` - the process identifier

## Manual instrumentation

The telemetry module can be used to create spans for app specific operations, with the same helpers the framework uses. The functions are safe to call even without the OpenTelemetry API installed, returning a no-op span, so the app does not need to check for its availability:

```python
with appier.telemetry.span("resize_image", attributes={"image.id": image.id}) as span:
    resize(image)
```

* `span(name, kind=KIND_INTERNAL, attributes=None, context=None)` - context manager that starts a span, sets it as the current one for the duration of the context and marks it as failed if an exception is raised
* `span_callable(callable, context=None)` - context manager that creates an internal span named after the fully qualified name of the callable
* `wrap(callable, target=None)` - wraps a callable so that its later execution (eg: in another thread) continues the current trace, optionally naming the span after `target`
* `start_span(name, kind=KIND_INTERNAL, attributes=None, context=None)`, `attach(span, context=None)`, `detach(token)` - lower level operations to start a span and manage the current context, the span must be ended by the caller
* `get_context(root=False)` - retrieves the current trace context (or an empty one when `root` is set) to be used as the parent of new spans
* `get_span()` - retrieves the current span, so that it can be changed by the code running under it
* `set_error(span, exception=None, type=None)` - marks the span as failed, recording the exception (if any) and setting the error type
* `is_enabled()` - determines if the OpenTelemetry API is installed

The `kind` of a span is one of `KIND_SERVER`, `KIND_CLIENT` or `KIND_INTERNAL` (default), corresponding to the OpenTelemetry span kinds.

## Configuration

The telemetry behavior can be configured with the following settings (to learn more read the [Configuration](configuration.md) guide):

| Name                   | Type   | Default | Description                                                                                                                |
| ---------------------- | ------ | ------- | -------------------------------------------------------------------------------------------------------------------------- |
| **TELEMETRY_CONTINUE** | `bool` | `True`  | If the traces of the callers should be continued from their trace headers (`traceparent` or `sentry-trace`), otherwise every request starts a new trace. |
| **OTEL_SERVICE_NAME**  | `str`  | `None`  | The service name of the resource built by `appier.telemetry.resource()` (eg: by the Sentry part of Appier Extras), if not provided the base name of the app is used. |
