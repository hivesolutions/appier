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

import unittest
import threading

import appier


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.app = appier.App()

    def tearDown(self):
        self.app.unload()

    def test_child(self):
        state = dict(count=0)

        def on_child():
            state["count"] += 1

        self.app.bind("child", on_child)
        self.app.child()

        self.assertEqual(state["count"], 1)

    def test_route(self):
        state = dict()

        class RouteApp(appier.App):
            def routes(self):
                return [("GET", "/hello/<int:id>", self.hello)]

            def hello(self, id):
                state["route"] = self.request.route
                return "hello %d" % id

        app = RouteApp()
        try:
            response = app.get("/hello/1")
            self.assertEqual(response.code, 200)
            self.assertEqual(response.data, b"hello 1")
            self.assertEqual(state["route"], "/hello/<int:id>")

            response = app.get("/unknown")
            self.assertEqual(response.code, 404)
        finally:
            app.unload()

    def test_trigger_background(self):
        state = dict(requests=[])

        def on_event(*args, **kwargs):
            state["requests"].append(self.app.request)

        def trigger():
            self.app.trigger_background("event", "value")

        self.app.bind("event", on_event)
        self.app._request = appier.Request("GET", "/other")
        try:
            thread = threading.Thread(target=trigger)
            thread.start()
            thread.join()
        finally:
            self.app._request = self.app._mock

        if not self.app._request_ctx:
            self.assertEqual(state["requests"], [])
            return

        self.assertEqual(state["requests"], [self.app._mock])
        self.assertEqual(self.app.request_ctx, None)

    def test_locale(self):
        self.app.locales = ("en_us", "pt_pt", "es_es")
        self.app._register_bundle(dict(hello="Hello"), "en_us")
        self.app._register_bundle(dict(hello="Olá"), "pt_pt")
        self.app._register_bundle(dict(hello="Bonjour"), "fr")

        result = self.app.to_locale("hello")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", locale="en_us")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", locale="en-us")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", locale="pt_pt")
        self.assertEqual(result, "Olá")

        result = self.app.to_locale("hello", locale="pt-pt")
        self.assertNotEqual(result, "Olá")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", locale="fr_fr")
        self.assertEqual(result, "Bonjour")

        result = self.app.to_locale("hello", locale="fr")
        self.assertEqual(result, "Bonjour")

        result = self.app.to_locale("hello", locale="es_es")
        self.assertNotEqual(result, "Hola")
        self.assertEqual(result, "Hello")

        result = self.app.has_locale("hello", locale="pt_pt")
        self.assertEqual(result, True)

        result = self.app.has_locale("Hello", locale="pt_pt")
        self.assertEqual(result, False)

        result = self.app.has_locale("hello", locale="fr_fr")
        self.assertEqual(result, True)

        result = self.app.has_locale("hello", locale="fr")
        self.assertEqual(result, True)

        result = self.app.has_locale("Hello", locale="fr")
        self.assertEqual(result, False)

        result = self.app.has_locale("hello", locale="es_es")
        self.assertEqual(result, False)

        result = self.app.has_locale("Hello", locale="es_es")
        self.assertEqual(result, False)

        self.app._register_bundle(dict(hello="Hola"), "es_es")

        result = self.app.to_locale("hello", locale="es_es")
        self.assertEqual(result, "Hola")

        result = self.app.to_locale("hello", locale="en")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", locale="pt")
        self.assertEqual(result, "Olá")

        result = self.app.to_locale("hello", locale="es")
        self.assertEqual(result, "Hola")

        result = self.app.to_locale("bye")
        self.assertEqual(result, "bye")

        result = self.app.to_locale("bye", locale="cn")
        self.assertEqual(result, "bye")

        self.app._register_bundle(dict(bye="Bye"), "en_us")

        result = self.app.to_locale("bye")
        self.assertEqual(result, "Bye")

        result = self.app.to_locale("bye", locale="en_us")
        self.assertEqual(result, "Bye")

        result = self.app.to_locale("bye", locale="pt_pt")
        self.assertEqual(result, "Bye")

        result = self.app.to_locale("bye", locale="pt_pt", fallback=False)
        self.assertEqual(result, "bye")

        result = self.app.has_locale("bye", locale="en_us")
        self.assertEqual(result, True)

        result = self.app.has_locale("Bye", locale="en_us")
        self.assertEqual(result, False)

        result = self.app.has_locale("bye", locale="pt_pt")
        self.assertEqual(result, False)

        result = self.app.has_locale("Bye", locale="pt_pt")
        self.assertEqual(result, False)

    def test_locale_context(self):
        self.app.locales = ("en_us", "pt_pt", "es_es")
        self.app._register_bundle(dict(hello="Hello"), "en_us", context="extra")

        result = self.app.to_locale("hello")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", context="extra")
        self.assertEqual(result, "Hello")

        result = self.app.to_locale("hello", context="other")
        self.assertEqual(result, "hello")

        result = self.app.has_locale("hello", context="extra")
        self.assertEqual(result, True)

        result = self.app.has_locale("hello", context="other")
        self.assertEqual(result, False)

        self.app._unregister_bundle(dict(hello="Hello"), "en_us", context="extra")

        result = self.app.has_locale("hello", context="extra")
        self.assertEqual(result, False)

    def test_field(self):
        request = appier.Request("GET", "/")
        request.set_params(
            dict(
                name=["john doe"],
                message=[""],
                valid_email=["john@doe.com"],
                invalid_email=["john"],
                valid_length=["1234"],
                invalid_length=["12345"],
                weight=["70.5"],
                weight_nan=["nan"],
                weight_inf=["inf"],
                weight_overflow=["1e309"],
                weight_invalid=["abc"],
                data_invalid=["{"],
            )
        )
        self.app._request = request

        value = self.app.field("name")
        self.assertEqual(value, "john doe")

        value = self.app.field("message", mandatory=True)
        self.assertEqual(value, "")

        value = self.app.field(
            "valid_email", mandatory=True, not_empty=True, validation=(appier.is_email,)
        )
        self.assertEqual(value, "john@doe.com")

        value = self.app.field(
            "valid_length",
            mandatory=True,
            not_empty=True,
            validation=((appier.string_lt, 5),),
        )
        self.assertEqual(value, "1234")

        self.assertRaises(
            appier.OperationalError, lambda: self.app.field("other", mandatory=True)
        )

        self.assertRaises(
            appier.OperationalError,
            lambda: self.app.field("message", mandatory=True, not_empty=True),
        )

        self.assertRaises(
            appier.ValidationInternalError,
            lambda: self.app.field(
                "invalid_email",
                mandatory=True,
                not_empty=True,
                validation=(appier.is_email,),
            ),
        )

        self.assertRaises(
            appier.ValidationInternalError,
            lambda: self.app.field(
                "invalid_length",
                mandatory=True,
                not_empty=True,
                validation=((appier.string_lt, 5),),
            ),
        )

        value = self.app.field("weight", cast=float)
        self.assertEqual(value, 70.5)

        for name in ("weight_nan", "weight_inf", "weight_overflow", "weight_invalid"):
            with self.assertRaises(appier.OperationalError) as context:
                self.app.field(name, cast=float)
            self.assertEqual(context.exception.code, 400)
            self.assertEqual(
                context.exception.message,
                "Field '%s' not compatible with type 'float'" % name,
            )

        with self.assertRaises(appier.OperationalError) as context:
            self.app.field("weight_invalid", cast=int)
        self.assertEqual(
            context.exception.message,
            "Field 'weight_invalid' not compatible with type 'int'",
        )

        with self.assertRaises(appier.OperationalError) as context:
            self.app.field("data_invalid", cast=dict)
        self.assertEqual(
            context.exception.message,
            "Field 'data_invalid' not compatible with type 'dict'",
        )

    def test_slugify(self):
        result = self.app.slugify("hello world")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "hello-world")

        result = self.app.slugify("olá mundo")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "ola-mundo")

    def test_pyslugify(self):
        if not self.app.pyslugify:
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("No python-slugify engine present")

        result = self.app.slugify_pyslugify("hello world")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "hello-world")

        result = self.app.slugify_pyslugify("olá mundo")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "ola-mundo")

        result = self.app.slugify_pyslugify("你好世界")
        self.assertEqual(result, "ni-hao-shi-jie")

        result = self.app.slugify_pyslugify(
            appier.legacy.bytes("你好世界", encoding="utf-8")
        )
        self.assertEqual(type(result), str)
        self.assertEqual(result, "ni-hao-shi-jie")

    def test_slugier(self):
        if not self.app.slugier:
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("No slugier engine present")

        result = self.app.slugify_slugier("hello world")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "hello-world")

        result = self.app.slugify_slugier("olá mundo")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "ola-mundo")

        result = self.app.slugify_slugier("Relógio Skagen Aaren Kulør")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "relogio-skagen-aaren-kulor")

        result = self.app.slugify_slugier("Crème Brûlée 1ª Edição Nº 5")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "creme-brulee-1a-edicao-no-5")

        result = self.app.slugify_slugier("Straße Łódź España Þór Ștefan Țară")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "strasse-lodz-espana-thor-stefan-tara")

        for index in range(0xC0, 0x180):
            result = self.app.slugify_slugier(appier.legacy.unichr(index))
            self.assertEqual(type(result), str)
            self.assertNotIn("%", result)

        result = self.app.slugify_slugier("你好世界")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "%e4%bd%a0%e5%a5%bd%e4%b8%96%e7%95%8c")

        result = self.app.slugify_slugier(
            appier.legacy.bytes("你好世界", encoding="utf-8")
        )
        self.assertEqual(type(result), str)
        self.assertEqual(result, "%e4%bd%a0%e5%a5%bd%e4%b8%96%e7%95%8c")

    def test_url_for(self):
        result = self.app.url_for("app.login")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "/login")

        result = self.app.url_for("app.login", query="query_string")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "/login?query_string")

        result = self.app.url_for("app.login", params=dict(query="query_string"))
        self.assertEqual(type(result), str)
        self.assertEqual(result, "/login?query=query_string")

        result = self.app.url_for("static", filename="hello.txt")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "/static/hello.txt")

        result = self.app.url_for("static", filename="hello.txt", compress="gzip")
        self.assertEqual(type(result), str)
        self.assertEqual(result, "/static/hello.txt?compress=gzip")

    def test_filters(self):
        if not self.app.jinja:
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("No Jinja2 template engine present")

        template = appier.Template("{{ message|locale }}")
        result = self.app.template(template, message="hello")
        self.assertEqual(result, "hello")

        template = appier.Template("{{ message|nl_to_br }}")
        result = self.app.template(template, message="hello\n")
        self.assertEqual(result, "hello<br/>\n")

        template = appier.Template("{{ message|sp_to_nbsp }}")
        result = self.app.template(template, message="hello world")
        self.assertEqual(result, "hello&nbsp;world")

    def test_unset_filter(self):
        if not self.app.jinja:
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("No Jinja2 template engine present")

        template = appier.Template("{{ message|unset('world') }}")
        result = self.app.template(template)
        self.assertEqual(result, appier.legacy.u("world"))
        result = self.app.template(template, message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

        template = appier.Template("{{ message|unset(default = 'world') }}")
        result = self.app.template(template)
        self.assertEqual(result, appier.legacy.u("world"))
        result = self.app.template(template, message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

        template = appier.Template(
            "{{ message|unset(default = 'world', empty = True) }}"
        )
        result = self.app.template(template, message="")
        self.assertEqual(result, appier.legacy.u("world"))
        result = self.app.template(template, message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

        template = appier.Template(
            "{{ message|unset(default = 'world', extra = ('',)) }}"
        )
        result = self.app.template(template, message="")
        self.assertEqual(result, appier.legacy.u("world"))
        result = self.app.template(template, message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

        template = appier.Template(
            "{{ message|unset(default = 'world', extra = ('', 't')) }}"
        )
        result = self.app.template(template, message="t")
        self.assertEqual(result, appier.legacy.u("world"))
        result = self.app.template(template, message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

    def test_locale_filter(self):
        if not self.app.jinja:
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("No Jinja2 template engine present")

        self.app._register_bundle(
            {"hello": appier.legacy.u("olá"), "world": appier.legacy.u("mundo")},
            "pt_pt",
        )

        template = appier.Template("{{ message|locale }}")
        result = self.app.template(template, locale="pt_pt", message="hello")
        self.assertEqual(result, appier.legacy.u("olá"))
        result = self.app.template(template, locale="en_us", message="hello")
        self.assertEqual(result, appier.legacy.u("hello"))

        template = appier.Template("{{ 'hello'|locale }}")
        result = self.app.template(template, locale="pt_pt")
        self.assertEqual(result, appier.legacy.u("olá"))
        result = self.app.template(template, locale="en_us")
        self.assertEqual(result, appier.legacy.u("hello"))

    def test_css_abs(self):
        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(image.jpg)"
        )
        self.assertEqual(result, b"url(http://www.example/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(https://www.example/\\2)", b"url(image.jpg)"
        )
        self.assertEqual(result, b"url(https://www.example/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(https://example.com/image.jpg)"
        )
        self.assertEqual(result, b"url(https://example.com/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b'url("https://example.com/image.jpg")'
        )
        self.assertEqual(result, b'url("https://example.com/image.jpg")')

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(/image.jpg)"
        )
        self.assertEqual(result, b"url(/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(data:image/png;base64,iVBORw0K)"
        )
        self.assertEqual(result, b"url(data:image/png;base64,iVBORw0K)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)",
            b"url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3C/svg%3E\")",
        )
        self.assertEqual(
            result,
            b"url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3C/svg%3E\")",
        )

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url('data:image/gif;base64,R0lGODlh')"
        )
        self.assertEqual(result, b"url('data:image/gif;base64,R0lGODlh')")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(DATA:image/png;base64,iVBORw0K)"
        )
        self.assertEqual(result, b"url(DATA:image/png;base64,iVBORw0K)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"URL(HTTPS://example.com/image.jpg)"
        )
        self.assertEqual(result, b"URL(HTTPS://example.com/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b'url( "data:image/png;base64,iVBORw0K" )'
        )
        self.assertEqual(result, b'url( "data:image/png;base64,iVBORw0K" )')

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url( image.jpg )"
        )
        self.assertEqual(result, b"url(http://www.example/image.jpg )")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"URL(  image.jpg)"
        )
        self.assertEqual(result, b"url(http://www.example/image.jpg)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)", b"url(#gradient)"
        )
        self.assertEqual(result, b"url(#gradient)")

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)",
            b"url(\"data:image/svg+xml,%3Csvg%3E%3Cpath fill='url(%23g)'/%3E%3C/svg%3E\")",
        )
        self.assertEqual(
            result,
            b"url(\"data:image/svg+xml,%3Csvg%3E%3Cpath fill='url(%23g)'/%3E%3C/svg%3E\")",
        )

        result = appier.base.CSS_ABS_REGEX.sub(
            b"url(http://www.example/\\2)",
            b'.a{background:url(image.jpg)}.b{mask:url("data:image/svg+xml,%3Csvg/%3E")}',
        )
        self.assertEqual(
            result,
            b'.a{background:url(http://www.example/image.jpg)}.b{mask:url("data:image/svg+xml,%3Csvg/%3E")}',
        )
