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

import appier


class ExceptionsTest(unittest.TestCase):
    def test_encoding(self):
        exception = appier.AppierException(message="Olá Mundo")
        self.assertEqual(str(exception), "Olá Mundo")

        message_u = appier.legacy.u("Olá Mundo")
        exception = appier.AppierException(message=message_u)
        self.assertEqual(str(exception), "Olá Mundo")
        self.assertEqual(appier.legacy.UNICODE(exception), appier.legacy.u("Olá Mundo"))

    def test_validation(self):
        errors = dict(name=["is empty"])
        error = appier.ValidationError(errors, object)
        errors_s = error.errors_s()

        self.assertEqual(errors_s, "name => is empty")

        errors = dict(name=["Olá Mundo"])
        error = appier.ValidationError(errors, object)
        errors_s = error.errors_s()

        self.assertEqual(errors_s, appier.legacy.u("name => Olá Mundo"))

        errors = dict(name=[appier.legacy.u("Olá Mundo")])
        error = appier.ValidationError(errors, object)
        errors_s = error.errors_s()

        self.assertEqual(errors_s, appier.legacy.u("name => Olá Mundo"))

    def test_http_error_read_json(self):
        reads = []

        def read():
            reads.append(True)
            return b'{"name": "Ol\xc3\xa1", "code": 404}'

        error = appier.HTTPError(appier.MockObject(read=read), code=404, extended=False)
        self.assertEqual(error.read_json(), dict(name=appier.legacy.u("Olá"), code=404))
        self.assertEqual(error.read_json(), dict(name=appier.legacy.u("Olá"), code=404))
        self.assertEqual(len(reads), 1)

        error = appier.HTTPError(
            appier.MockObject(read=lambda: appier.legacy.u('["first", "second"]')),
            code=404,
            extended=False,
        )
        self.assertEqual(error.read_json(), ["first", "second"])

        for data in (
            b"<html><body>404 page not found</body></html>",
            b"<html><body>caf\xe9</body></html>",
            b"",
            None,
        ):
            error = appier.HTTPError(
                appier.MockObject(read=lambda: data), code=404, extended=False
            )
            self.assertEqual(error.read_json(), None)

        def fail():
            raise IOError("Connection closed")

        error = appier.HTTPError(appier.MockObject(read=fail), code=502, extended=False)
        self.assertEqual(error.read_json(), None)
        self.assertRaises(IOError, error.read)

        error = appier.HTTPError(None, code=500, extended=False)
        self.assertEqual(error.read_json(), None)
