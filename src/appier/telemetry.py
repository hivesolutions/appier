#!/usr/bin/python
# -*- coding: utf-8 -*-

# Hive Appier Framework
# Copyright (c) 2008-2024 Hive Solutions Lda.
#
# This file is part of Hive Appier Framework.
#
# Hive Appier Framework is free software: you can redistribute it and/or modify
# it under the terms of the Apache License as published by the Apache
# Foundation, either version 2.0 of the License, or (at your option) any
# later version.
#
# Hive Appier Framework is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# Apache License for more details.
#
# You should have received a copy of the Apache License along with
# Hive Appier Framework. If not, see <http://www.apache.org/licenses/>.

"""appier.telemetry

Vendor neutral telemetry facade that creates the spans of the
framework (requests, routes, outbound calls and background work)
named and attributed according to the OpenTelemetry semantic
conventions. Uses the OpenTelemetry API when it's installed and
runs as a no-op otherwise, so that no backend is ever required.
"""

__author__ = "João Magalhães <joamag@hive.pt>"
""" The author(s) of the module """

__copyright__ = "Copyright (c) 2008-2024 Hive Solutions Lda."
""" The copyright for the module """

__license__ = "Apache License, Version 2.0"
""" The license for the module """

import os
import re
import contextlib

from . import legacy
from . import config

try:
    import opentelemetry.trace
    import opentelemetry.context
    import opentelemetry.trace.propagation.tracecontext
except ImportError:
    opentelemetry = None

KIND_SERVER = "server"
""" The kind of span that represents the handling of
a request received by the application (server side) """

KIND_CLIENT = "client"
""" The kind of span that represents an outbound request
performed by the application (client side) """

KIND_INTERNAL = "internal"
""" The kind of span that represents an internal operation
of the application (eg: route handler or background work) """

METHODS = (
    "CONNECT",
    "DELETE",
    "GET",
    "HEAD",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
    "QUERY",
    "TRACE",
)
""" The sequence of HTTP methods known by the semantic conventions,
any other method is reported as other to avoid high cardinality """

PORT_REGEX = re.compile(r"^[0-9]{1,5}$")
""" The regular expression used to validate the (ASCII) port of
the host of a request, as its value comes from the client """

REDACTED = "REDACTED"
""" The value that replaces the values of the query string of
the URLs that are set as attributes, as they may contain secrets """

QUERY_KEY_REGEX = re.compile(r"^[A-Za-z0-9_.\-\[\]]+$")
""" The regular expression of the query string keys that are kept
in the URLs set as attributes, any other part (eg: without a value
or encoded) is replaced as a whole, as it may contain a secret """

SENTRY_TRACE_REGEX = re.compile(r"^[ \t]*([0-9a-f]{32})-([0-9a-f]{16})(-[01])?[ \t]*$")
""" The regular expression used to parse the Sentry trace header
so that it can be converted into a W3C trace parent header """

TARGETS = []
""" The list of hosts that receive the trace context headers in
the outbound requests, any other host never receives them, so
that trace identifiers are not leaked to third parties """

TRACER = opentelemetry.trace.get_tracer("appier") if opentelemetry else None
""" The tracer to be used in the creation of the spans, as
the OpenTelemetry proxy tracer is used the tracer provider may
be set after the loading of this module """

PROPAGATOR = (
    opentelemetry.trace.propagation.tracecontext.TraceContextTextMapPropagator()
    if opentelemetry
    else None
)
""" The propagator for the W3C trace context headers (trace parent
and trace state), used for both incoming and outgoing requests """


class NoopSpan(object):
    """
    Span class that does nothing, used when the OpenTelemetry
    API is not installed so that the code creating spans does
    not need to verify their existence.
    """

    def set_attribute(self, key, value):
        pass

    def set_attributes(self, attributes):
        pass

    def update_name(self, name):
        pass

    def record_exception(self, exception, *args, **kwargs):
        pass

    def set_status(self, *args, **kwargs):
        pass

    def is_recording(self):
        return False

    def end(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception_value, traceback):
        return False


NOOP_SPAN = NoopSpan()
""" The global no-op span instance, returned whenever a span
is requested and the OpenTelemetry API is not installed """


def is_enabled():
    """
    Determines if the telemetry is enabled, meaning that the
    OpenTelemetry API is installed and that the spans are sent
    to the tracer provider that has been set (if any).

    :rtype: bool
    :return: If the OpenTelemetry API is installed and in use.
    """

    return True if opentelemetry else False


def set_targets(targets):
    """
    Sets the list of hosts that receive the trace context headers
    in the outbound requests, a host matches a target when both
    are equal or when the host is a sub-domain of the target.

    :type targets: List
    :param targets: The list of hosts (eg: api.example.com) that
    are meant to receive the trace context headers.
    """

    global TARGETS
    TARGETS = [target.strip().lower() for target in targets if target.strip()]


def get_context(root=False):
    """
    Retrieves the current trace context, so that it can be used
    latter (eg: background work) as the parent of new spans.

    :type root: bool
    :param root: If an empty context should be returned instead, so
    that the spans created under it start a new trace.
    :rtype: Context
    :return: The current (or empty) trace context or an invalid value
    in case the OpenTelemetry API is not installed.
    """

    if not opentelemetry:
        return None
    if root:
        return opentelemetry.context.Context()
    return opentelemetry.context.get_current()


def get_span():
    """
    Retrieves the span that is current, so that it can be changed
    (eg: marked as failed) by the code running under it.

    :rtype: Span
    :return: The current span or the no-op span in case the
    OpenTelemetry API is not installed.
    """

    if not opentelemetry:
        return NOOP_SPAN
    return opentelemetry.trace.get_current_span()


def start_span(name, kind=KIND_INTERNAL, attributes=None, context=None):
    """
    Starts a new span with the provided name and kind, the span
    must be ended by the caller and is not set as the current one.

    :type name: String
    :param name: The name of the span, that should follow the semantic
    conventions and have a low cardinality.
    :type kind: String
    :param kind: The kind of span (server, client or internal).
    :type attributes: Dictionary
    :param attributes: The attributes to be set at the creation of the
    span, available to the sampler.
    :type context: Context
    :param context: The parent context of the span, in case it's not
    provided the current context is used instead.
    :rtype: Span
    :return: The span that has been started or a no-op span in case
    the OpenTelemetry API is not installed.
    """

    if not opentelemetry:
        return NOOP_SPAN
    kind = getattr(opentelemetry.trace.SpanKind, kind.upper())
    return TRACER.start_span(
        name, context=context, kind=kind, attributes=_attributes(attributes)
    )


def attach(span, context=None):
    """
    Sets the provided span as the current one, returning the token
    that should be used to restore the previous context.

    :type span: Span
    :param span: The span to be set as the current one.
    :type context: Context
    :param context: The context to be extended with the span, in case
    it's not provided the current context is used instead.
    :rtype: Object
    :return: The token to be used in the detach operation.
    """

    if not opentelemetry:
        return None
    context = opentelemetry.trace.set_span_in_context(span, context=context)
    return opentelemetry.context.attach(context)


def detach(token):
    """
    Restores the context that was current before the attach operation
    that returned the provided token.

    :type token: Object
    :param token: The token returned by the attach operation.
    """

    if not opentelemetry or token == None:
        return
    opentelemetry.context.detach(token)


def set_error(span, exception=None, type=None):
    """
    Marks the provided span as failed, recording the exception (if any)
    and setting the error type attribute.

    :type span: Span
    :param span: The span to be marked as failed.
    :type exception: Exception
    :param exception: The exception that caused the failure.
    :type type: String
    :param type: The error type to be used when there's no exception
    to be used for its calculus (eg: an HTTP status code).
    """

    if not opentelemetry or not span.is_recording():
        return
    if exception:
        span.record_exception(exception)
        type = _type(exception)
    span.set_attribute("error.type", type or "_OTHER")
    span.set_status(
        opentelemetry.trace.Status(
            opentelemetry.trace.StatusCode.ERROR,
            description=str(exception) if exception else None,
        )
    )


def span(name, kind=KIND_INTERNAL, attributes=None, context=None):
    """
    Context manager that starts a new span and sets it as the current
    one for the duration of the context, marking it as failed in case
    an exception is raised.

    In case the OpenTelemetry API is not installed the no-op span is
    returned directly, avoiding the cost of the context manager.

    :type name: String
    :param name: The name of the span to be created.
    :type kind: String
    :param kind: The kind of span (server, client or internal).
    :type attributes: Dictionary
    :param attributes: The attributes to be set at the creation of the
    span, available to the sampler.
    :type context: Context
    :param context: The parent context of the span, in case it's not
    provided the current context is used instead.
    :rtype: Span
    :return: The span that is current for the duration of the context.
    """

    if not opentelemetry:
        return NOOP_SPAN
    return _span(name, kind=kind, attributes=attributes, context=context)


def span_callable(callable, context=None):
    """
    Context manager that creates a new internal span that represents
    the execution of the provided callable (eg: route handler or a job)
    named after its fully qualified name.

    :type callable: Function
    :param callable: The callable whose execution is represented.
    :type context: Context
    :param context: The parent context of the span, in case it's not
    provided the current context is used instead.
    :rtype: Span
    :return: The span that is current for the duration of the context.
    """

    if not opentelemetry:
        return NOOP_SPAN

    # in case the current span is not recorded (sampled out) its children
    # would not be recorded either, so the span is not even created
    current = opentelemetry.trace.get_current_span()
    is_valid = current.get_span_context().is_valid
    if context == None and is_valid and not current.is_recording():
        return NOOP_SPAN

    name = _name(callable)
    return span(name, attributes={"code.function.name": name}, context=context)


def wrap(callable, target=None):
    """
    Wraps the provided callable so that its execution, that is going
    to happen latter (eg: in a different thread), continues the trace
    that is current at the time of the wrapping.

    :type callable: Function
    :param callable: The callable to be wrapped.
    :type target: Function
    :param target: The callable that names the span, in case the provided
    callable is a closure around it (eg: async handling of a route).
    :rtype: Function
    :return: The wrapped callable or the callable itself in case the
    OpenTelemetry API is not installed.
    """

    if not opentelemetry:
        return callable

    context = get_context()

    def wrapper(*args, **kwargs):
        with span_callable(target or callable, context=context):
            return callable(*args, **kwargs)

    return wrapper


def start_request(request):
    """
    Starts the server span for the provided request, continuing the
    trace of the caller (if any) and setting it as the current span.

    The span is ended by the end request operation that should be
    called once the response status and size are known.

    :type request: Request
    :param request: The request to start the server span for.
    """

    if not opentelemetry:
        return

    # builds the context of the caller from the incoming trace headers
    # and starts the server span with the attributes that are known
    # at this stage and that may be used by the sampler
    context = _extract(request)
    method = _method(request.method)
    span = start_span(
        _method_name(method),
        kind=KIND_SERVER,
        attributes={
            "http.request.method": method,
            "http.request.method_original": (
                None if method == request.method else request.method
            ),
            "url.path": request.path,
            "url.scheme": request.scheme,
        },
        context=context,
    )

    # in case the span is going to be recorded sets the remaining
    # attributes of the request, avoiding their calculus otherwise
    if span.is_recording():
        host, port = _host(_server(request))
        span.set_attributes(
            _attributes(
                {
                    "server.address": host,
                    "server.port": port,
                    "client.address": request.get_address(),
                    "user_agent.original": request.get_header("User-Agent"),
                    "http.request.body.size": request.in_length,
                }
            )
        )

    # sets the span as the current one so that the spans created during
    # the handling of the request become its children
    request.span = span
    request.span_t = attach(span, context=context)


def end_request(request, exception=None):
    """
    Ends the server span of the provided request (if any), setting
    the route, response status and size and restoring the context
    that was current before the request.

    :type request: Request
    :param request: The request to end the server span for.
    :type exception: Exception
    :param exception: The exception that escaped the handling of the
    request (eg: in serialization), marking the span as failed.
    """

    span = getattr(request, "span", None)
    if not span:
        return

    # in case the span is being recorded sets the attributes that are
    # only known at the end of the request and the final name of the span
    # that includes the (low cardinality) route template when matched
    if span.is_recording():
        method = _method(request.method)
        route = request.route
        result_l = request.result_l
        is_size = isinstance(result_l, int) and result_l >= 0
        span.set_attributes(
            _attributes(
                {
                    "http.route": route,
                    "http.response.status_code": None if exception else request.code,
                    "http.response.body.size": result_l if is_size else None,
                }
            )
        )
        if route:
            span.update_name("%s %s" % (_method_name(method), route))

        # marks the span as failed for an escaped exception or for server
        # errors, as the client errors (4xx) are not considered failures
        # of the server itself
        if exception:
            set_error(span, exception)
        elif request.code and request.code >= 500:
            set_error(span, request.exception, type=str(request.code))

    # restores the context that was current before the request and
    # ends the span, unsetting both values from the request
    detach(request.span_t)
    span.end()
    request.span = None
    request.span_t = None


def start_client(method, url, headers):
    """
    Starts the client span for an outbound request, injecting the
    trace context headers in case the host of the URL is one of the
    propagation targets.

    :type method: String
    :param method: The HTTP method of the outbound request.
    :type url: String
    :param url: The URL of the outbound request, whose path is dropped
    and whose query string values are redacted before being set as an
    attribute, as both may contain secrets (eg: tokens).
    :type headers: Dictionary
    :param headers: The headers of the outbound request, where the trace
    context headers are injected (in case the host is a target).
    :rtype: Span
    :return: The client span that has been started.
    """

    if not opentelemetry:
        return NOOP_SPAN

    parse = legacy.urlparse(url)
    method_n = _method(method)
    span = start_span(
        _method_name(method_n),
        kind=KIND_CLIENT,
        attributes={
            "http.request.method": method_n,
            "http.request.method_original": None if method_n == method else method,
            "url.full": _url(parse),
            "server.address": parse.hostname,
            "server.port": _port(parse),
        },
    )

    # injects the trace context headers of the client span, so that the
    # remote server continues the trace, but only for the hosts that are
    # considered targets (avoids leaking trace identifiers)
    if _is_target(parse.hostname):
        context = opentelemetry.trace.set_span_in_context(span)
        PROPAGATOR.inject(headers, context=context)

    return span


def end_client(span, code=None, exception=None):
    """
    Ends the provided client span, setting the response status code
    and marking it as failed in case of an error.

    :type span: Span
    :param span: The client span to be ended.
    :type code: int
    :param code: The HTTP status code of the response, if any.
    :type exception: Exception
    :param exception: The exception raised by the outbound request.
    """

    if not isinstance(code, int):
        code = None
    if code and span.is_recording():
        span.set_attribute("http.response.status_code", code)
    if exception and not code:
        set_error(span, exception)
    elif code and code >= 400:
        set_error(span, type=str(code))
    span.end()


def strip(headers, url):
    """
    Removes the trace context headers from the provided headers in case
    the host of the URL is not one of the propagation targets, used when
    an outbound request is redirected (eg: to a third party host).

    :type headers: Dictionary
    :param headers: The headers of the (redirected) outbound request, from
    which the trace context headers are removed (case insensitive).
    :type url: String
    :param url: The URL of the (redirected) outbound request.
    """

    if not opentelemetry:
        return
    if _is_target(legacy.urlparse(url).hostname):
        return
    for name in list(headers.keys()):
        if not name.lower() in ("traceparent", "tracestate"):
            continue
        del headers[name]


def resource(owner):
    """
    Builds the resource attributes that identify the provided
    application (service) according to the semantic conventions.

    The service name is the one in the OTEL_SERVICE_NAME configuration
    or the base name of the application otherwise.

    :type owner: App
    :param owner: The application to build the resource attributes for.
    :rtype: Dictionary
    :return: The resource attributes of the application, without the
    ones whose value is not known.
    """

    return _attributes(
        {
            "service.name": config.conf("OTEL_SERVICE_NAME", owner.name_b),
            "service.version": owner.version,
            "service.instance.id": owner.uid,
            "deployment.environment.name": owner.instance,
            "host.name": owner.hostname,
            "process.pid": os.getpid(),
        }
    )


@contextlib.contextmanager
def _span(name, kind=KIND_INTERNAL, attributes=None, context=None):
    span = start_span(name, kind=kind, attributes=attributes, context=context)
    token = attach(span, context=context)
    try:
        yield span
    except Exception as exception:
        set_error(span, exception)
        raise
    finally:
        detach(token)
        span.end()


def _extract(request):
    # in case the continuation of the trace of the caller is disabled
    # every request starts a new trace (incoming headers are ignored)
    if not config.conf("TELEMETRY_CONTINUE", True, cast=bool):
        return None

    # retrieves the W3C trace context headers from the request falling
    # back to the Sentry trace header, converted into a trace parent
    traceparent = request.get_header("Traceparent")
    tracestate = request.get_header("Tracestate")
    if not traceparent:
        traceparent = _sentry_trace(request.get_header("Sentry-Trace"))
    if not traceparent:
        return None

    # builds the carrier with the trace context headers and extracts the
    # context from it, notice that the propagator validates the values
    carrier = dict(traceparent=traceparent)
    if tracestate:
        carrier["tracestate"] = tracestate
    return PROPAGATOR.extract(carrier)


def _sentry_trace(value):
    if not value:
        return None
    match = SENTRY_TRACE_REGEX.match(value)
    if not match:
        return None
    # converts the sampling decision into the trace flags, notice that a
    # deferred decision (no flag) is converted into not sampled, so the
    # remote parent samplers decide (eg: ratio based for not sampled)
    trace_id, span_id, sampled = match.groups()
    flags = "01" if sampled == "-1" else "00"
    return "00-%s-%s-%s" % (trace_id, span_id, flags)


def _is_target(host):
    if not host:
        return False
    host = host.lower()
    for target in TARGETS:
        if host == target or host.endswith("." + target):
            return True
    return False


def _url(parse):
    # builds the URL without the user information and the path and with
    # the values of the query string redacted, keeping only the (simple)
    # names of the parameters, as the rest may contain secrets (eg: API
    # keys or tokens placed in the path, as done by some clients)
    parts = [part for part in parse.query.split("&") if part]
    query_s = "&".join(_query_part(part) for part in parts)
    netloc = parse.hostname or ""
    if ":" in netloc:
        netloc = "[%s]" % netloc
    port = _port(parse)
    if port:
        netloc += ":%d" % port
    url = "%s://%s" % (parse.scheme, netloc)
    return url + "?" + query_s if query_s else url


def _query_part(part):
    key, sep, _value = part.partition("=")
    if not sep or not QUERY_KEY_REGEX.match(key):
        return REDACTED
    return "%s=%s" % (key, REDACTED)


def _server(request):
    # retrieves the host of the request from the headers (as done by
    # the request itself) falling back to the server values of the
    # environment, never failing on invalid values (eg: port)
    host = request.get_header("X-Forwarded-Host") or request.get_header("Host")
    if host:
        return host
    environ = request.environ or dict()
    name = environ.get("SERVER_NAME", None)
    port = environ.get("SERVER_PORT", None)
    if not name:
        return None
    return "%s:%s" % (name, port) if port else name


def _port(parse):
    # retrieves the port of the parsed URL, which raises an error for
    # values that are not valid (eg: IPv6 address without brackets),
    # in which case no port is returned, as telemetry must never break
    try:
        return parse.port
    except ValueError:
        return None


def _host(host):
    if not host:
        return (None, None)
    if host.endswith("]") or (host.count(":") > 1 and not host.startswith("[")):
        return (host, None)
    if not ":" in host:
        return (host, None)
    host, _sep, port = host.rpartition(":")
    if not PORT_REGEX.match(port) or int(port) > 65535:
        return (host, None)
    return (host, int(port))


def _method(method):
    return method if method in METHODS else "_OTHER"


def _method_name(method):
    # the name of the span uses a generic value for the methods that are
    # not known, as required by the semantic conventions
    return "HTTP" if method == "_OTHER" else method


def _name(callable):
    callable = getattr(callable, "__wrapped__", callable)
    module = getattr(callable, "__module__", None)
    name = getattr(callable, "__qualname__", None)
    if not name:
        instance = getattr(callable, "__self__", None)
        name = getattr(callable, "__name__", None) or callable.__class__.__name__
        if instance:
            name = instance.__class__.__name__ + "." + name
    return module + "." + name if module else name


def _type(exception):
    cls = exception.__class__
    module = cls.__module__
    if module in (None, "builtins", "exceptions"):
        return cls.__name__
    return module + "." + cls.__name__


def _attributes(attributes):
    if not attributes:
        return attributes
    return dict((key, value) for key, value in attributes.items() if not value == None)
