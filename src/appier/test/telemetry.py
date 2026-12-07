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

__author__ = "João Magalhães <joamag@hive.pt>"
""" The author(s) of the module """

__copyright__ = "Copyright (c) 2008-2024 Hive Solutions Lda."
""" The copyright for the module """

__license__ = "Apache License, Version 2.0"
""" The license for the module """

import os
import time
import functools
import wsgiref.simple_server
import calendar
import datetime
import threading
import unittest

import appier

try:
    import opentelemetry.trace
    import opentelemetry.context
except ImportError:
    opentelemetry = None

try:
    import requests
except ImportError:
    requests = None

try:
    import opentelemetry.sdk.trace
    import opentelemetry.sdk.trace.export
    import opentelemetry.sdk.trace.sampling
    import opentelemetry.sdk.trace.export.in_memory_span_exporter

    SDK = True
except ImportError:
    SDK = False

TRACE_ID = "0af7651916cd43dd8448eb211c80319c"
""" The trace identifier used in the incoming trace headers """

SPAN_ID = "b7ad6b7169203331"
""" The span identifier used in the incoming trace headers """


class TelemetryApp(appier.App):
    def routes(self):
        return [
            ("GET", "/hello/<int:id>", self.hello),
            ("GET", "/fail", self.fail),
            ("GET", "/missing", self.missing),
            ("POST", "/echo", self.echo),
            ("GET", "/cyclic", self.cyclic),
            ("GET", "/async", self.hello_async, True),
            ("GET", "/async_fail", self.fail_async, True),
        ]

    def hello(self, id):
        return "hello %d" % id

    def fail(self):
        raise appier.OperationalError(message="failure")

    def missing(self):
        raise appier.NotFoundError(message="missing")

    def echo(self):
        return self.request.get_data()

    def cyclic(self):
        value = dict()
        value["self"] = value
        return value

    def hello_async(self, **kwargs):
        self.done.set()

    def fail_async(self, **kwargs):
        self.go.wait(10.0)
        self.done.set()
        raise appier.OperationalError(message="failure")


class TelemetryJob(object):
    def __call__(self):
        pass


class TelemetryResponse(object):
    def getcode(self):
        raise KeyError("code")


class TelemetryTest(unittest.TestCase):
    def setUp(self):
        self.app = TelemetryApp()
        self.app.done = threading.Event()
        self.app.go = threading.Event()
        self._targets = appier.telemetry.TARGETS
        self._tracer = appier.telemetry.TRACER
        self.exporter = None
        if SDK and appier.telemetry.is_enabled():
            exporter_m = opentelemetry.sdk.trace.export.in_memory_span_exporter
            self.exporter = exporter_m.InMemorySpanExporter()
            provider = opentelemetry.sdk.trace.TracerProvider()
            provider.add_span_processor(
                opentelemetry.sdk.trace.export.SimpleSpanProcessor(self.exporter)
            )
            appier.telemetry.TRACER = provider.get_tracer("appier")

    def tearDown(self):
        self.app.unload()
        appier.telemetry.TARGETS = self._targets
        appier.telemetry.TRACER = self._tracer

    def test_noop_span(self):
        span = appier.telemetry.NoopSpan()

        self.assertEqual(span.set_attribute("key", "value"), None)
        self.assertEqual(span.set_attributes(dict(key="value")), None)
        self.assertEqual(span.update_name("name"), None)
        self.assertEqual(span.record_exception(Exception()), None)
        self.assertEqual(span.set_status(None), None)
        self.assertEqual(span.is_recording(), False)
        self.assertEqual(span.end(), None)

        with span as value:
            self.assertEqual(value, span)

    def test_is_enabled(self):
        result = appier.telemetry.is_enabled()
        self.assertEqual(result, True if opentelemetry else False)

    def test_set_targets(self):
        appier.telemetry.set_targets([" API.example.com ", "", "hive.pt"])
        self.assertEqual(appier.telemetry.TARGETS, ["api.example.com", "hive.pt"])

        appier.telemetry.set_targets([])
        self.assertEqual(appier.telemetry.TARGETS, [])

    def test_get_context(self):
        context = appier.telemetry.get_context()

        if not appier.telemetry.is_enabled():
            self.assertEqual(context, None)
            return

        self.assertEqual(context, opentelemetry.context.get_current())

        with appier.telemetry.span("current"):
            context = appier.telemetry.get_context(root=True)
            self.assertEqual(
                opentelemetry.trace.get_current_span(context).is_recording(), False
            )
            self.assertEqual(dict(context), dict())

    def test_get_span(self):
        span = appier.telemetry.get_span()

        if not appier.telemetry.is_enabled():
            self.assertEqual(span, appier.telemetry.NOOP_SPAN)
            return

        self.assertEqual(span.is_recording(), False)

        self._ensure_exporter()

        with appier.telemetry.span("current") as current:
            self.assertEqual(appier.telemetry.get_span(), current)

    def test_start_span(self):
        if not appier.telemetry.is_enabled():
            span = appier.telemetry.start_span("noop")
            self.assertEqual(span, appier.telemetry.NOOP_SPAN)
            return

        self._ensure_exporter()

        span = appier.telemetry.start_span(
            "test",
            kind=appier.telemetry.KIND_CLIENT,
            attributes={"key": "value", "empty": None},
        )
        span.end()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 1)
        self.assertEqual(spans[0].name, "test")
        self.assertEqual(spans[0].kind, opentelemetry.trace.SpanKind.CLIENT)
        self.assertEqual(dict(spans[0].attributes), {"key": "value"})
        self.assertEqual(spans[0].parent, None)

    def test_attach(self):
        if not appier.telemetry.is_enabled():
            token = appier.telemetry.attach(appier.telemetry.NOOP_SPAN)
            self.assertEqual(token, None)
            return

        self._ensure_exporter()

        span = appier.telemetry.start_span("test")
        token = appier.telemetry.attach(span)
        try:
            self.assertEqual(opentelemetry.trace.get_current_span(), span)
        finally:
            appier.telemetry.detach(token)
        span.end()

        self.assertNotEqual(opentelemetry.trace.get_current_span(), span)

    def test_detach(self):
        result = appier.telemetry.detach(None)
        self.assertEqual(result, None)

    def test_set_error(self):
        result = appier.telemetry.set_error(appier.telemetry.NOOP_SPAN)
        self.assertEqual(result, None)

        if not appier.telemetry.is_enabled():
            return

        self._ensure_exporter()

        span = appier.telemetry.start_span("test")
        appier.telemetry.set_error(span, appier.OperationalError(message="failure"))
        span.end()

        span = appier.telemetry.start_span("test")
        appier.telemetry.set_error(span, type="502")
        span.end()

        span = appier.telemetry.start_span("test")
        appier.telemetry.set_error(span)
        span.end()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 3)
        self.assertEqual(
            spans[0].attributes["error.type"], "appier.exceptions.OperationalError"
        )
        self.assertEqual(
            spans[0].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )
        self.assertEqual(spans[0].status.description, "failure")
        self.assertEqual(spans[0].events[0].name, "exception")
        self.assertEqual(spans[1].attributes["error.type"], "502")
        self.assertEqual(
            spans[1].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )
        self.assertEqual(spans[1].events, ())
        self.assertEqual(spans[2].attributes["error.type"], "_OTHER")

    def test_span(self):
        with appier.telemetry.span("noop") as span:
            pass

        if not appier.telemetry.is_enabled():
            self.assertEqual(span, appier.telemetry.NOOP_SPAN)
            return

        self._ensure_exporter()
        self.exporter.clear()

        with appier.telemetry.span("parent") as parent:
            self.assertEqual(opentelemetry.trace.get_current_span(), parent)
            with appier.telemetry.span("child") as child:
                self.assertEqual(opentelemetry.trace.get_current_span(), child)

        self.assertRaises(KeyError, lambda: self._raise_span(KeyError("key")))

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 3)
        self.assertEqual(spans[0].name, "child")
        self.assertEqual(spans[0].parent.span_id, spans[1].context.span_id)
        self.assertEqual(spans[1].name, "parent")
        self.assertEqual(
            spans[1].status.status_code, opentelemetry.trace.StatusCode.UNSET
        )
        self.assertEqual(spans[2].name, "failure")
        self.assertEqual(spans[2].attributes["error.type"], "KeyError")
        self.assertEqual(
            spans[2].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )

    def test_span_callable(self):
        self._ensure_exporter()

        with appier.telemetry.span_callable(self.app.hello):
            pass

        response = self.app.get("/hello/1")
        self.assertEqual(response.code, 200)

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 3)
        self.assertEqual(spans[0].name, "appier.test.telemetry.TelemetryApp.hello")
        self.assertEqual(
            spans[0].attributes["code.function.name"],
            "appier.test.telemetry.TelemetryApp.hello",
        )
        self.assertEqual(spans[1].name, spans[0].name)
        self.assertEqual(spans[1].kind, opentelemetry.trace.SpanKind.INTERNAL)
        self.assertEqual(spans[1].parent.span_id, spans[2].context.span_id)
        self.assertEqual(spans[2].kind, opentelemetry.trace.SpanKind.SERVER)

        self.exporter.clear()
        sampling = opentelemetry.sdk.trace.sampling
        provider = opentelemetry.sdk.trace.TracerProvider(
            sampler=sampling.ParentBased(
                sampling.ALWAYS_OFF, local_parent_not_sampled=sampling.ALWAYS_ON
            )
        )
        provider.add_span_processor(
            opentelemetry.sdk.trace.export.SimpleSpanProcessor(self.exporter)
        )
        appier.telemetry.TRACER = provider.get_tracer("appier")

        with appier.telemetry.span("parent") as parent:
            self.assertEqual(parent.is_recording(), False)
            with appier.telemetry.span_callable(self.app.hello) as child:
                self.assertEqual(child.is_recording(), True)

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 1)
        self.assertEqual(spans[0].name, "appier.test.telemetry.TelemetryApp.hello")

    def test_span_callable_execution(self):
        self._ensure_exporter()

        state = dict(errors=[])
        thread = appier.ExecutionThread()

        def stop(error=None):
            state["errors"].append(error)
            thread.stop()

        def failure():
            raise appier.OperationalError(message="failure")

        with appier.telemetry.span("parent") as parent:
            thread.insert_work(failure, target_time=time.time() - 1, callback=stop)
        thread.run()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0].name, "parent")
        self.assertEqual(spans[1].name.split(".")[-1], "failure")
        self.assertEqual(spans[1].context.trace_id, parent.get_span_context().trace_id)
        self.assertEqual(spans[1].parent.span_id, parent.get_span_context().span_id)
        self.assertEqual(
            spans[1].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )
        self.assertEqual(len(state["errors"]), 1)

    def test_span_callable_execution_root(self):
        self._ensure_exporter()

        thread = appier.ExecutionThread()

        def job():
            pass

        thread.insert_work(
            job,
            target_time=time.time() - 1,
            callback=lambda error=None: thread.stop(),
            root=True,
        )
        with appier.telemetry.span("active"):
            thread.run()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0].name.split(".")[-1], "job")
        self.assertEqual(spans[0].parent, None)
        self.assertNotEqual(spans[0].context.trace_id, spans[1].context.trace_id)

    def test_span_callable_cron(self):
        self._ensure_exporter()

        def job():
            pass

        scheduler = appier.CronScheduler(None)
        scheduler.schedule(
            job, "11", now=datetime.datetime(2013, 1, 1, hour=1, minute=1)
        )
        with appier.telemetry.span("active"):
            scheduler.tick(
                now_ts=calendar.timegm(
                    datetime.datetime(2013, 1, 1, hour=1, minute=11).utctimetuple()
                )
            )

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0].name.split(".")[-1], "job")
        self.assertEqual(spans[0].parent, None)
        self.assertNotEqual(spans[0].context.trace_id, spans[1].context.trace_id)

    def test_wrap(self):
        method = lambda: None

        if not appier.telemetry.is_enabled():
            self.assertEqual(appier.telemetry.wrap(method), method)
            return

        self._ensure_exporter()

        state = dict()

        def work(value):
            state["value"] = value
            state["span"] = opentelemetry.trace.get_current_span()

        with appier.telemetry.span("parent") as parent:
            wrapper = appier.telemetry.wrap(work, target=self.app.hello)

        thread = threading.Thread(target=wrapper, args=(1,))
        thread.start()
        thread.join()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        self.assertEqual(state["value"], 1)
        self.assertEqual(
            state["span"].get_span_context().span_id, spans[1].context.span_id
        )
        self.assertEqual(spans[1].name, "appier.test.telemetry.TelemetryApp.hello")
        self.assertEqual(spans[1].parent.span_id, parent.get_span_context().span_id)

    def test_wrap_async(self):
        self._ensure_exporter()

        response = self.app.get("/async")
        self.assertEqual(response.code, 200)
        self.assertEqual(self.app.done.wait(10.0), True)

        for _index in range(100):
            if len(self.exporter.get_finished_spans()) == 2:
                break
            time.sleep(0.05)

        spans = self.exporter.get_finished_spans()
        names = [span.name for span in spans]
        server = spans[names.index("GET /async")]
        work = spans[names.index("appier.test.telemetry.TelemetryApp.hello_async")]
        self.assertEqual(work.context.trace_id, server.context.trace_id)
        self.assertEqual(work.parent.span_id, server.context.span_id)
        self.assertEqual(work.status.status_code, opentelemetry.trace.StatusCode.UNSET)

        self.app.done.clear()
        self.exporter.clear()

        response = self.app.get("/async_fail")
        self.assertEqual(response.code, 200)
        self.app.go.set()
        self.assertEqual(self.app.done.wait(10.0), True)

        for _index in range(100):
            if len(self.exporter.get_finished_spans()) == 2:
                break
            time.sleep(0.05)

        spans = self.exporter.get_finished_spans()
        names = [span.name for span in spans]
        work = spans[names.index("appier.test.telemetry.TelemetryApp.fail_async")]
        self.assertEqual(work.status.status_code, opentelemetry.trace.StatusCode.ERROR)
        self.assertEqual(
            work.attributes["error.type"], "appier.exceptions.OperationalError"
        )

    def test_start_request(self):
        response = self.app.get(
            "/hello/1",
            headers=[
                ("Traceparent", "00-%s-%s-01" % (TRACE_ID, SPAN_ID)),
                ("Tracestate", "vendor=value"),
                ("User-Agent", "appier-test"),
                ("Host", "app.example.com:8080"),
            ],
        )
        self.assertEqual(response.code, 200)
        self.assertEqual(response.data, b"hello 1")

        if not appier.telemetry.is_enabled():
            return

        self._ensure_exporter()

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        span = spans[1]
        self.assertEqual(span.name, "GET /hello/<int:id>")
        self.assertEqual(span.kind, opentelemetry.trace.SpanKind.SERVER)
        self.assertEqual(format(span.context.trace_id, "032x"), TRACE_ID)
        self.assertEqual(format(span.parent.span_id, "016x"), SPAN_ID)
        self.assertEqual(span.parent.is_remote, True)
        self.assertEqual(span.context.trace_state.get("vendor"), "value")
        self.assertEqual(span.attributes["http.request.method"], "GET")
        self.assertEqual(span.attributes["url.path"], "/hello/1")
        self.assertEqual(span.attributes["url.scheme"], "http")
        self.assertEqual(span.attributes["server.address"], "app.example.com")
        self.assertEqual(span.attributes["server.port"], 8080)
        self.assertEqual(span.attributes["client.address"], "127.0.0.1")
        self.assertEqual(span.attributes["user_agent.original"], "appier-test")
        self.assertEqual(span.attributes["http.request.body.size"], 0)
        self.assertEqual("http.request.method_original" in span.attributes, False)

        response = self.app.get(
            "/hello/2", headers=[("Sentry-Trace", "%s-%s-1" % (TRACE_ID, SPAN_ID))]
        )
        self.assertEqual(response.code, 200)

        span = self.exporter.get_finished_spans()[3]
        self.assertEqual(format(span.context.trace_id, "032x"), TRACE_ID)
        self.assertEqual(format(span.parent.span_id, "016x"), SPAN_ID)

        response = self.app.get(
            "/hello/3", headers=[("Traceparent", "00-invalid-invalid-01")]
        )
        self.assertEqual(response.code, 200)

        span = self.exporter.get_finished_spans()[5]
        self.assertNotEqual(format(span.context.trace_id, "032x"), TRACE_ID)
        self.assertEqual(span.parent, None)

        response = self.app.post("/echo", data=b"hello world")
        self.assertEqual(response.code, 200)

        span = self.exporter.get_finished_spans()[7]
        self.assertEqual(span.name, "POST /echo")
        self.assertEqual(span.attributes["http.request.body.size"], 11)
        self.assertEqual(span.attributes["http.response.body.size"], 11)

        response = self.app.get("/hello/4", headers=[("Host", "example.com:\u00b2")])
        self.assertEqual(response.code, 200)

        span = self.exporter.get_finished_spans()[9]
        self.assertEqual(span.attributes["server.address"], "example.com")
        self.assertEqual("server.port" in span.attributes, False)

        appier.conf_s("TELEMETRY_CONTINUE", "0")
        try:
            with appier.telemetry.span("outer"):
                response = self.app.get(
                    "/hello/5",
                    headers=[("Traceparent", "00-%s-%s-01" % (TRACE_ID, SPAN_ID))],
                )
        finally:
            appier.conf_r("TELEMETRY_CONTINUE")
        self.assertEqual(response.code, 200)

        span = self.exporter.get_finished_spans()[11]
        self.assertEqual(span.name, "GET /hello/<int:id>")
        self.assertNotEqual(format(span.context.trace_id, "032x"), TRACE_ID)
        self.assertEqual(span.parent, None)

        response = self.app.method("PURGE", "/hello/6")
        self.assertEqual(response.code, 404)

        span = self.exporter.get_finished_spans()[13]
        self.assertEqual(span.name, "HTTP")
        self.assertEqual(span.attributes["http.request.method"], "_OTHER")
        self.assertEqual(span.attributes["http.request.method_original"], "PURGE")

    def test_end_request(self):
        response = self.app.get("/fail")
        self.assertEqual(response.code, 500)

        if not appier.telemetry.is_enabled():
            return

        self._ensure_exporter()

        response = self.app.get("/missing")
        self.assertEqual(response.code, 404)

        response = self.app.get("/unknown")
        self.assertEqual(response.code, 404)

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 5)

        span = spans[1]
        self.assertEqual(span.name, "GET /fail")
        self.assertEqual(span.attributes["http.route"], "/fail")
        self.assertEqual(span.attributes["http.response.status_code"], 500)
        self.assertEqual(
            span.attributes["error.type"], "appier.exceptions.OperationalError"
        )
        self.assertEqual(span.status.status_code, opentelemetry.trace.StatusCode.ERROR)
        self.assertEqual(
            spans[0].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )

        span = spans[3]
        self.assertEqual(span.name, "GET /missing")
        self.assertEqual(span.attributes["http.response.status_code"], 404)
        self.assertEqual("error.type" in span.attributes, False)
        self.assertEqual(span.status.status_code, opentelemetry.trace.StatusCode.UNSET)

        span = spans[4]
        self.assertEqual(span.name, "GET")
        self.assertEqual("http.route" in span.attributes, False)
        self.assertEqual(span.attributes["http.response.status_code"], 404)

        request = appier.Request(method="GET", path="/")
        request.span = appier.telemetry.start_span("detached")
        request.span_t = None
        request.code = 503
        appier.telemetry.end_request(request)
        self.assertEqual(request.span, None)

        span = self.exporter.get_finished_spans()[5]
        self.assertEqual(span.attributes["error.type"], "503")
        self.assertEqual("http.response.body.size" in span.attributes, False)

        self.assertEqual(appier.telemetry.end_request(request), None)
        self.assertEqual(appier.telemetry.end_request(object()), None)

        self.assertRaises(ValueError, lambda: self.app.get("/cyclic"))

        def before_request():
            raise appier.OperationalError(message="before")

        self.app.bind("before_request", before_request)
        try:
            self.assertRaises(appier.OperationalError, lambda: self.app.get("/hello/1"))
        finally:
            self.app.unbind("before_request", before_request)

        spans = self.exporter.get_finished_spans()
        span = spans[7]
        self.assertEqual(span.name, "GET /cyclic")
        self.assertEqual(span.attributes["error.type"], "ValueError")
        self.assertEqual("http.response.status_code" in span.attributes, False)
        self.assertEqual(span.status.status_code, opentelemetry.trace.StatusCode.ERROR)
        span = spans[8]
        self.assertEqual(span.name, "GET")
        self.assertEqual(
            span.attributes["error.type"], "appier.exceptions.OperationalError"
        )
        self.assertEqual(span.status.status_code, opentelemetry.trace.StatusCode.ERROR)

    def test_start_client(self):
        headers = dict()
        span = appier.telemetry.start_client("GET", "https://api.example.com/", headers)
        appier.telemetry.end_client(span, code=200)
        self.assertEqual(headers, dict())

        if not appier.telemetry.is_enabled():
            self.assertEqual(span, appier.telemetry.NOOP_SPAN)
            return

        self._ensure_exporter()

        appier.telemetry.set_targets(["example.com"])

        headers = dict()
        span = appier.telemetry.start_client(
            "GET", "https://api.example.com:8443/path?key=secret&page=1", headers
        )
        appier.telemetry.end_client(span, code=200)

        traceparent = headers["traceparent"]
        self.assertEqual(traceparent.startswith("00-"), True)
        self.assertEqual(int(traceparent[-2:], 16) & 0x01, 0x01)

        headers = dict()
        span = appier.telemetry.start_client(
            "GET", "https://api.example.com.attacker.com/", headers
        )
        appier.telemetry.end_client(span, code=200)
        self.assertEqual(headers, dict())

        headers = dict()
        span = appier.telemetry.start_client("PURGE", "http://cdn.hive.pt/", headers)
        appier.telemetry.end_client(span)
        self.assertEqual(headers, dict())

        headers = dict()
        span = appier.telemetry.start_client("GET", "http://::1:8080/path", headers)
        appier.telemetry.end_client(span, code=200)
        self.assertEqual(headers, dict())

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 5)
        span = spans[1]
        self.assertEqual(span.name, "GET")
        self.assertEqual(span.kind, opentelemetry.trace.SpanKind.CLIENT)
        self.assertEqual(
            span.attributes["url.full"],
            "https://api.example.com:8443?key=REDACTED&page=REDACTED",
        )
        self.assertEqual(span.attributes["server.address"], "api.example.com")
        self.assertEqual(span.attributes["server.port"], 8443)
        self.assertEqual(span.attributes["http.response.status_code"], 200)
        self.assertEqual(
            traceparent,
            "00-%032x-%016x-%02x"
            % (span.context.trace_id, span.context.span_id, span.context.trace_flags),
        )
        span = spans[3]
        self.assertEqual(span.name, "HTTP")
        self.assertEqual(span.attributes["http.request.method_original"], "PURGE")
        span = spans[4]
        self.assertEqual(span.attributes["url.full"], "http://")
        self.assertEqual("server.port" in span.attributes, False)

    def test_start_client_http(self):
        self._ensure_exporter()

        state = dict()

        def resolver(url, method, headers, data, silent, timeout, **kwargs):
            state["headers"] = dict(headers)
            if url.startswith("http://fail.example.com"):
                raise appier.legacy.HTTPError(url, 503, "Unavailable", {}, None)
            if url.startswith("http://socket.example.com"):
                raise IOError("connection refused")
            if url.startswith("http://code.example.com"):
                return TelemetryResponse()
            return appier.http.HTTPResponse(data=b"ok", code=201, headers=dict())

        appier.http._resolve_telemetry = resolver
        appier.telemetry.set_targets(["hive.pt"])
        try:
            result = appier.get(
                "http://api.hive.pt/path", params=dict(key="secret"), client="telemetry"
            )
            self.assertEqual(result, b"ok")
            self.assertEqual("traceparent" in state["headers"], True)

            result = appier.post(
                "http://example.com/path", data_j=dict(key="secret"), client="telemetry"
            )
            self.assertEqual(result, b"ok")
            self.assertEqual("traceparent" in state["headers"], False)

            self.assertRaises(
                appier.HTTPError,
                lambda: appier.get("http://fail.example.com/", client="telemetry"),
            )
            self.assertRaises(
                IOError,
                lambda: appier.get("http://socket.example.com/", client="telemetry"),
            )
            self.assertRaises(
                KeyError,
                lambda: appier.get("http://code.example.com/", client="telemetry"),
            )
        finally:
            del appier.http._resolve_telemetry

        spans = self.exporter.get_finished_spans()
        self.assertEqual(len(spans), 5)
        self.assertEqual(spans[4].attributes["error.type"], "KeyError")
        self.assertEqual(spans[0].name, "GET")
        self.assertEqual(
            spans[0].attributes["url.full"], "http://api.hive.pt:80?key=REDACTED"
        )
        self.assertEqual(spans[0].attributes["http.response.status_code"], 201)
        self.assertEqual(spans[1].name, "POST")
        self.assertEqual(spans[2].attributes["http.response.status_code"], 503)
        self.assertEqual(spans[2].attributes["error.type"], "503")
        self.assertEqual(spans[3].attributes["error.type"], "OSError")
        self.assertEqual(
            spans[3].status.status_code, opentelemetry.trace.StatusCode.ERROR
        )

    def test_end_client(self):
        result = appier.telemetry.end_client(appier.telemetry.NOOP_SPAN, code="200")
        self.assertEqual(result, None)

        if not appier.telemetry.is_enabled():
            return

        self._ensure_exporter()

        span = appier.telemetry.start_client("GET", "http://example.com/", dict())
        appier.telemetry.end_client(span, code=404, exception=Exception("not found"))

        span = appier.telemetry.start_client("GET", "http://example.com/", dict())
        appier.telemetry.end_client(span, code="invalid")

        spans = self.exporter.get_finished_spans()
        self.assertEqual(spans[0].attributes["http.response.status_code"], 404)
        self.assertEqual(spans[0].attributes["error.type"], "404")
        self.assertEqual(spans[0].events, ())
        self.assertEqual("http.response.status_code" in spans[1].attributes, False)
        self.assertEqual(
            spans[1].status.status_code, opentelemetry.trace.StatusCode.UNSET
        )

    def test_strip(self):
        headers = dict(Traceparent="00-%s-%s-01" % (TRACE_ID, SPAN_ID))
        appier.telemetry.strip(headers, "http://example.com/")

        if not appier.telemetry.is_enabled():
            self.assertEqual("Traceparent" in headers, True)
            return

        self.assertEqual(headers, dict())

        appier.telemetry.set_targets(["example.com"])

        headers = dict(traceparent="value", tracestate="state", Accept="*/*")
        appier.telemetry.strip(headers, "http://api.example.com/")
        self.assertEqual(
            headers, dict(traceparent="value", tracestate="state", Accept="*/*")
        )

        appier.telemetry.strip(headers, "http://other.com/")
        self.assertEqual(headers, dict(Accept="*/*"))

    def test_strip_redirect(self):
        self._ensure_exporter()

        state = dict()

        def target(environ, start_response):
            state[environ["PATH_INFO"]] = environ.get("HTTP_TRACEPARENT")
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]

        def redirect(environ, start_response):
            host = "localhost" if environ["PATH_INFO"] == "/away" else "127.0.0.1"
            location = "http://%s:%d%s" % (
                host,
                server_t.server_port,
                environ["PATH_INFO"],
            )
            start_response("302 Found", [("Location", location)])
            return [b""]

        server_t = wsgiref.simple_server.make_server("127.0.0.1", 0, target)
        server_r = wsgiref.simple_server.make_server("127.0.0.1", 0, redirect)
        for server in (server_t, server_r):
            thread = threading.Thread(target=server.serve_forever)
            thread.daemon = True
            thread.start()

        appier.telemetry.set_targets(["127.0.0.1"])
        try:
            clients = [("legacy", False)]
            if requests:
                clients.extend([("requests", False), ("requests", True)])
            for client, reuse in clients:
                state.clear()
                for path in ("/away", "/stay"):
                    url = "http://127.0.0.1:%d%s" % (server_r.server_port, path)
                    result = appier.get(url, client=client, reuse=reuse)
                    self.assertEqual(result, b"ok")

                self.assertEqual(state["/away"], None)
                self.assertEqual(state["/stay"].startswith("00-"), True)
        finally:
            for server in (server_t, server_r):
                server.shutdown()
                server.server_close()

    def test_resource(self):
        resource = appier.telemetry.resource(self.app)

        self.assertEqual(resource["service.name"], self.app.name_b)
        self.assertEqual(resource["service.instance.id"], self.app.uid)
        self.assertEqual(resource["host.name"], self.app.hostname)
        self.assertEqual(resource["process.pid"], os.getpid())
        self.assertEqual("deployment.environment.name" in resource, False)

        appier.conf_s("OTEL_SERVICE_NAME", "service")
        try:
            resource = appier.telemetry.resource(self.app)
        finally:
            appier.conf_r("OTEL_SERVICE_NAME")

        self.assertEqual(resource["service.name"], "service")

    def test__sentry_trace(self):
        result = appier.telemetry._sentry_trace(None)
        self.assertEqual(result, None)

        result = appier.telemetry._sentry_trace("%s-%s-1" % (TRACE_ID, SPAN_ID))
        self.assertEqual(result, "00-%s-%s-01" % (TRACE_ID, SPAN_ID))

        result = appier.telemetry._sentry_trace("%s-%s-0" % (TRACE_ID, SPAN_ID))
        self.assertEqual(result, "00-%s-%s-00" % (TRACE_ID, SPAN_ID))

        result = appier.telemetry._sentry_trace("%s-%s" % (TRACE_ID, SPAN_ID))
        self.assertEqual(result, "00-%s-%s-00" % (TRACE_ID, SPAN_ID))

        result = appier.telemetry._sentry_trace(
            "%s-%s-1\r\nX-Header: 1" % (TRACE_ID, SPAN_ID)
        )
        self.assertEqual(result, None)

        result = appier.telemetry._sentry_trace("invalid")
        self.assertEqual(result, None)

    def test__is_target(self):
        appier.telemetry.set_targets(["example.com"])

        self.assertEqual(appier.telemetry._is_target("example.com"), True)
        self.assertEqual(appier.telemetry._is_target("API.Example.com"), True)
        self.assertEqual(appier.telemetry._is_target("notexample.com"), False)
        self.assertEqual(appier.telemetry._is_target("example.com.evil.com"), False)
        self.assertEqual(appier.telemetry._is_target(None), False)

    def test__url(self):
        parse = appier.legacy.urlparse("https://user:pass@example.com/path?a=1&b&a=2")
        result = appier.telemetry._url(parse)
        self.assertEqual(result, "https://example.com?a=REDACTED&REDACTED&a=REDACTED")

        parse = appier.legacy.urlparse("http://example.com:8080")
        result = appier.telemetry._url(parse)
        self.assertEqual(result, "http://example.com:8080")

        parse = appier.legacy.urlparse("http://[::1]:8080/path?a=1")
        result = appier.telemetry._url(parse)
        self.assertEqual(result, "http://[::1]:8080?a=REDACTED")

        parse = appier.legacy.urlparse(
            "https://logs.example.com/inputs/TOKEN/tag/app/?SECRET&token%3Dsecret"
        )
        result = appier.telemetry._url(parse)
        self.assertEqual(result, "https://logs.example.com?REDACTED&REDACTED")

    def test__query_part(self):
        self.assertEqual(appier.telemetry._query_part("page=1"), "page=REDACTED")
        self.assertEqual(appier.telemetry._query_part("ids[]="), "ids[]=REDACTED")
        self.assertEqual(appier.telemetry._query_part("SECRET"), "REDACTED")
        self.assertEqual(appier.telemetry._query_part("token%3Dsecret"), "REDACTED")
        self.assertEqual(appier.telemetry._query_part("=secret"), "REDACTED")

    def test__server(self):
        request = appier.Request(
            "GET", "/", environ=dict(SERVER_NAME="example.com", SERVER_PORT="")
        )
        self.assertEqual(appier.telemetry._server(request), "example.com")

        request = appier.Request(
            "GET", "/", environ=dict(SERVER_NAME="example.com", SERVER_PORT="abc")
        )
        self.assertEqual(appier.telemetry._server(request), "example.com:abc")

        request = appier.Request("GET", "/", environ=dict())
        self.assertEqual(appier.telemetry._server(request), None)

        request = appier.Request("GET", "/", environ=dict(SERVER_PORT="80"))
        request.in_headers["Host"] = "host.example.com:8080"
        request.in_headers["X-Forwarded-Host"] = "proxy.example.com"
        self.assertEqual(appier.telemetry._server(request), "proxy.example.com")

    def test__port(self):
        parse = appier.legacy.urlparse("http://example.com:8080/")
        self.assertEqual(appier.telemetry._port(parse), 8080)

        parse = appier.legacy.urlparse("http://example.com/")
        self.assertEqual(appier.telemetry._port(parse), None)

        parse = appier.legacy.urlparse("http://::1:8080/")
        self.assertEqual(appier.telemetry._port(parse), None)

    def test__host(self):
        self.assertEqual(appier.telemetry._host(None), (None, None))
        self.assertEqual(appier.telemetry._host("example.com"), ("example.com", None))
        self.assertEqual(
            appier.telemetry._host("example.com:8080"), ("example.com", 8080)
        )
        self.assertEqual(
            appier.telemetry._host("example.com:abc"), ("example.com", None)
        )
        self.assertEqual(appier.telemetry._host("[::1]:8080"), ("[::1]", 8080))
        self.assertEqual(appier.telemetry._host("[::1]"), ("[::1]", None))
        self.assertEqual(appier.telemetry._host("::1"), ("::1", None))
        self.assertEqual(
            appier.telemetry._host("example.com:\u00b2"), ("example.com", None)
        )
        self.assertEqual(
            appier.telemetry._host("example.com:" + "1" * 5000), ("example.com", None)
        )
        self.assertEqual(
            appier.telemetry._host("example.com:65535"), ("example.com", 65535)
        )
        self.assertEqual(
            appier.telemetry._host("example.com:65536"), ("example.com", None)
        )

    def test__method(self):
        self.assertEqual(appier.telemetry._method("GET"), "GET")
        self.assertEqual(appier.telemetry._method("get"), "_OTHER")
        self.assertEqual(appier.telemetry._method("PURGE"), "_OTHER")
        self.assertEqual(appier.telemetry._method("QUERY"), "QUERY")
        self.assertEqual(appier.telemetry._method(None), "_OTHER")

    def test__method_name(self):
        self.assertEqual(appier.telemetry._method_name("GET"), "GET")
        self.assertEqual(appier.telemetry._method_name("_OTHER"), "HTTP")

    def test__name(self):
        result = appier.telemetry._name(self.app.hello)
        self.assertEqual(result, "appier.test.telemetry.TelemetryApp.hello")

        result = appier.telemetry._name(len)
        self.assertEqual(
            result, "builtins.len" if not str is bytes else "__builtin__.len"
        )

        composed = appier.execution.build_composed(self.app.hello, 0, 60, None, None)
        result = appier.telemetry._name(composed)
        self.assertEqual(result, "appier.test.telemetry.TelemetryApp.hello")

        result = appier.telemetry._name(TelemetryJob())
        self.assertEqual(result, "appier.test.telemetry.TelemetryJob")

        result = appier.telemetry._name(functools.partial(len))
        self.assertEqual(result.split(".")[-1], "partial")

    def test__type(self):
        result = appier.telemetry._type(KeyError("key"))
        self.assertEqual(result, "KeyError")

        result = appier.telemetry._type(appier.OperationalError(message="failure"))
        self.assertEqual(result, "appier.exceptions.OperationalError")

    def test__attributes(self):
        self.assertEqual(appier.telemetry._attributes(None), None)
        self.assertEqual(appier.telemetry._attributes(dict()), dict())
        self.assertEqual(
            appier.telemetry._attributes(dict(a=1, b=None, c=0, d="")),
            dict(a=1, c=0, d=""),
        )

    def _ensure_exporter(self):
        if not self.exporter:
            self.skipTest("OpenTelemetry SDK not available")

    def _raise_span(self, exception):
        with appier.telemetry.span("failure"):
            raise exception
