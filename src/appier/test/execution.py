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

import time
import calendar
import datetime
import unittest

import appier


class ExecutionTest(unittest.TestCase):

    def test_run(self):
        state = dict(exceptions=[], errors=[])
        app = appier.App()
        thread = appier.ExecutionThread()

        def failure():
            raise appier.OperationalError(message="failure")

        def callback(error=None):
            state["errors"].append(error)
            thread.stop()

        def on_exception(exception, **kwargs):
            state["exceptions"].append(exception)

        def on_exception_fail(exception, **kwargs):
            raise appier.OperationalError(message="handler")

        app.bind("exception", on_exception)
        try:
            thread.insert_work(failure, target_time=time.time() - 1, callback=callback)
            thread.run()

            app.bind("exception", on_exception_fail)
            thread.run_flag = True
            thread.insert_work(failure, target_time=time.time() - 1, callback=callback)
            thread.run()
        finally:
            app.unload()

        self.assertEqual(len(state["errors"]), 2)
        self.assertEqual(isinstance(state["errors"][0], appier.OperationalError), True)
        expected = state["errors"] if app._request_ctx else []
        self.assertEqual(state["exceptions"], expected)

    def test_insert_work(self):
        thread = appier.ExecutionThread()
        thread.insert_work(len, args=[[]], target_time=1.0)

        target_time, index, callable, callback, args, kwargs, context = (
            thread.work_list[0]
        )
        self.assertEqual(target_time, 1.0)
        self.assertEqual(index, 1)
        self.assertEqual(callable, len)
        self.assertEqual(callback, None)
        self.assertEqual(args, [[]])
        self.assertEqual(kwargs, {})
        self.assertEqual(context, appier.telemetry.get_context())

        with appier.telemetry.span("request"):
            thread.insert_work(len, args=[[]], target_time=2.0)
            thread.insert_work(len, args=[[]], target_time=3.0, root=True)

            _target_time, index, _callable, _callback, _args, _kwargs, context = sorted(
                thread.work_list
            )[1]
            self.assertEqual(index, 2)
            self.assertEqual(context, appier.telemetry.get_context())

        _target_time, index, _callable, _callback, _args, _kwargs, context = sorted(
            thread.work_list
        )[2]
        self.assertEqual(index, 3)
        self.assertEqual(context, appier.telemetry.get_context(root=True))

        thread = appier.ExecutionThread()
        with appier.telemetry.span("first"):
            thread.insert_work(len, args=[[]], target_time=1.0)
        with appier.telemetry.span("second"):
            thread.insert_work(len, args=[[]], target_time=1.0)
        thread.insert_work(min, args=[[1]], target_time=1.0)

        self.assertEqual([work[1] for work in sorted(thread.work_list)], [1, 2, 3])

    def test_interval_work(self):
        thread = appier.ExecutionThread()
        background_t = appier.execution.background_t
        appier.execution.background_t = thread
        try:
            with appier.telemetry.span("request"):
                result = appier.interval_work(len, args=[[]], initial=1.0, interval=60)
        finally:
            appier.execution.background_t = background_t

        self.assertEqual(result, 1.0)
        self.assertEqual(len(thread.work_list), 1)

        target_time, _index, callable, _callback, args, _kwargs, context = (
            thread.work_list[0]
        )
        self.assertEqual(target_time, 1.0)
        self.assertEqual(callable.__wrapped__, len)
        self.assertEqual(args, [[]])
        self.assertEqual(context, appier.telemetry.get_context(root=True))

    def test_minutes_eval(self):
        now = datetime.datetime(year=2014, month=1, day=1)
        result = appier.minutes_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, second=10)
        result = appier.minutes_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, second=10)
        result = appier.minutes_eval(30, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, second=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, second=30)
        result = appier.minutes_eval(30, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=1, second=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(
            year=2013, month=12, day=31, hour=23, minute=59, second=45
        )
        result = appier.minutes_eval(30, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, second=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, second=10)
        result = appier.minutes_eval(30.5, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, second=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(
            year=2014, month=1, day=1, second=30, microsecond=100000
        )
        result = appier.minutes_eval(30.5, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=1, second=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

    def test_hourly_eval(self):
        now = datetime.datetime(year=2014, month=1, day=1)
        result = appier.hourly_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, minute=10)
        result = appier.hourly_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, minute=10)
        result = appier.hourly_eval(1800, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2014, month=1, day=1, minute=30)
        result = appier.hourly_eval(1800, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=1, minute=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=23, minute=45)
        result = appier.hourly_eval(1800, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, minute=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(
            year=2014, month=1, day=1, minute=30, microsecond=100000
        )
        result = appier.hourly_eval(1800.5, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=1, minute=30)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

    def test_daily_eval(self):
        now = datetime.datetime(year=2014, month=1, day=1)
        result = appier.daily_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=2)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=1)
        result = appier.daily_eval(0, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=1)
        result = appier.daily_eval(3600, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=1)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, minute=13)
        result = appier.daily_eval(14400, now=now)
        expected_d = datetime.datetime(year=2013, month=12, day=31, hour=4)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(
            year=2013, month=12, day=31, hour=3, minute=59, second=59
        )
        result = appier.daily_eval(14400, now=now)
        expected_d = datetime.datetime(year=2013, month=12, day=31, hour=4)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=4, microsecond=1)
        result = appier.daily_eval(14400, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=4)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=5)
        result = appier.daily_eval(14400, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=4)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

        now = datetime.datetime(year=2013, month=12, day=31, hour=4, microsecond=100000)
        result = appier.daily_eval(14400.5, now=now)
        expected_d = datetime.datetime(year=2014, month=1, day=1, hour=4)
        expected_t = calendar.timegm(expected_d.utctimetuple())
        self.assertEqual(result, expected_t)

    def test_build_composed(self):
        def job():
            pass

        composed = appier.execution.build_composed(job, 0, 60, None, None)

        self.assertNotEqual(composed, job)
        self.assertEqual(composed.__wrapped__, job)

        thread = appier.ExecutionThread()
        background_t = appier.execution.background_t
        appier.execution.background_t = thread
        try:
            with appier.telemetry.span("run"):
                composed()
        finally:
            appier.execution.background_t = background_t

        self.assertEqual(len(thread.work_list), 1)

        target_time, _index, callable, _callback, _args, _kwargs, context = (
            thread.work_list[0]
        )
        self.assertEqual(target_time > 0, True)
        self.assertEqual(callable.__wrapped__, job)
        self.assertEqual(context, appier.telemetry.get_context(root=True))
