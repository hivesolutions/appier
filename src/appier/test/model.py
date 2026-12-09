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

from . import mock


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.app = appier.App()
        self.app._register_models_m(mock, "Mocks")

    def tearDown(self):
        self.app.unload()
        adapter = appier.get_adapter()
        adapter.drop_db()

    def test_basic(self):
        person = mock.Person(fill=False)
        person.name = "Name"

        self.assertEqual(person.name, "Name")
        self.assertEqual(person["name"], "Name")
        self.assertEqual(len(person), 1)

        person["age"] = 20

        self.assertEqual(person.age, 20)
        self.assertEqual(person["age"], 20)
        self.assertEqual(len(person), 2)

        self.assertEqual("age" in person, True)
        self.assertEqual("boss" in person, False)
        self.assertEqual(bool(person), True)

        del person["name"]

        self.assertRaises(AttributeError, lambda: person.name)
        self.assertRaises(KeyError, lambda: person["name"])

        del person.age

        self.assertRaises(AttributeError, lambda: person.age)
        self.assertRaises(KeyError, lambda: person["age"])

        self.assertEqual(bool(person), False)

    def test_find(self):
        result = mock.Person.find(age=1)
        self.assertEqual(len(result), 0)

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.save()

        result = mock.Person.find(age=1)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].age, 1)

    def test_find_in(self):
        cat = mock.Cat()
        cat.name = "NameCat"
        cat.save()

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.cats = [cat]
        person.save()

        person = mock.Person()
        person.age = 2
        person.name = "OtherName"
        person.save()

        result = mock.Person.find(age={"$in": [1, 3]})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "Name")

        result = mock.Person.find(age={"$in": [1, 2]}, sort=[("age", 1)])
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].name, "Name")
        self.assertEqual(result[1].name, "OtherName")

        result = mock.Person.find(age={"$in": [1, 2]}, name="OtherName")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].age, 2)

        result = mock.Person.find(age={"$in": []})
        self.assertEqual(len(result), 0)

        result = mock.Person.find(cats={"$in": [cat.identifier]})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "Name")

    def test_count(self):
        result = mock.Person.count()
        self.assertEqual(result, 0)

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.save()

        result = mock.Person.count()
        self.assertEqual(result, 1)

        result = mock.Person.count(age=1)
        self.assertEqual(result, 1)

        result = mock.Person.count(age=2)
        self.assertEqual(result, 0)

        result = mock.Person.count(age={"$in": [1, 2]})
        self.assertEqual(result, 1)

    def test_count_find(self):
        adapter = appier.get_adapter()
        if not adapter.name in ("mongo",):
            if not hasattr(self, "skipTest"):
                return
            self.skipTest("Adapter is not supported")

        result = mock.Person.count()
        self.assertEqual(result, 0)

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.save()

        result = mock.Person.count(**dict(find_d=["name:eq:Name"]))
        self.assertEqual(result, 1)

        result = mock.Person.count(**dict(find_d=["name:eq:OtherName"]))
        self.assertEqual(result, 0)

    def test_delete(self):
        result = mock.Person.count()
        self.assertEqual(result, 0)

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.save()

        result = mock.Person.count()
        self.assertEqual(result, 1)

        person.delete()

        result = mock.Person.count()
        self.assertEqual(result, 0)

    def test_advance(self):
        result = mock.Person.count()
        self.assertEqual(result, 0)

        person = mock.Person()
        person.age = 1
        person.name = "Name"
        person.save()

        result = mock.Person.count()
        self.assertEqual(result, 1)

        result = person.advance("age")
        self.assertEqual(result, 2)
        self.assertEqual(person.age, 2)

        person = person.reload()
        self.assertEqual(person.age, 2)

        result = person.advance("age", delta=2)
        self.assertEqual(result, 4)
        self.assertEqual(person.age, 4)

        person = person.reload()
        self.assertEqual(person.age, 4)

        result = person.advance("age", delta=-2)
        self.assertEqual(result, 2)
        self.assertEqual(person.age, 2)

        person = person.reload()
        self.assertEqual(person.age, 2)

    def test_validation(self):
        person = mock.Person()

        self.assertRaises(appier.ValidationError, person.save)

        person = mock.Person()
        person.name = "Name"
        person.save()

        person = mock.Person()
        person.name = "Name"

        self.assertRaises(appier.ValidationError, person.save)

    def test_map(self):
        person = mock.Person()
        person.name = "Name"

        self.assertEqual(person.name, "Name")

        person.save()

        self.assertEqual(person.identifier, 1)
        self.assertEqual(person.identifier_safe, 1)
        self.assertEqual(person.name, "Name")

        person_m = person.map()

        self.assertEqual(isinstance(person_m, dict), True)
        self.assertEqual(person_m["identifier"], 1)
        self.assertEqual(person_m["identifier_safe"], 1)
        self.assertEqual(person_m["name"], "Name")

        person.age = 20
        person.hidden = "Hidden"

        self.assertEqual(person.age, 20)
        self.assertEqual(person.hidden, "Hidden")

        person_m = person.map(all=True)

        self.assertEqual(isinstance(person_m, dict), True)
        self.assertEqual(person_m["identifier"], 1)
        self.assertEqual(person_m["identifier_safe"], 1)
        self.assertEqual(person_m["name"], "Name")
        self.assertEqual(person_m["age"], 20)
        self.assertEqual(person_m["hidden"], "Hidden")

        cat = mock.Cat()
        cat.name = "NameCat"

        self.assertEqual(cat.name, "NameCat")

        cat.save()

        self.assertEqual(cat.identifier, 1)

        person.cats = [cat]
        person.save()

        person_m = person.map(resolve=True, all=True)

        self.assertEqual(isinstance(person_m, dict), True)
        self.assertEqual(isinstance(person_m["cats"], list), True)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(person_m["cats"][0]["identifier"], 1)
        self.assertEqual(person_m["cats"][0]["identifier_safe"], 1)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")

        person = mock.Person.get(identifier=1)

        self.assertEqual(person.cats[0].name, "NameCat")

        person = mock.Person.get(identifier=1)

        person_m = person.map(all=True)

        self.assertEqual(person_m["cats"][0], 1)

        person_m = person.map(resolve=True, all=True)

        self.assertEqual(isinstance(person_m, dict), True)
        self.assertEqual(isinstance(person_m["cats"], list), True)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(person_m["cats"][0]["identifier"], 1)
        self.assertEqual(person_m["cats"][0]["identifier_safe"], 1)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")

    def test_increment(self):
        person = mock.Person()
        person.name = "Name1"
        person.save()

        self.assertEqual(person.identifier, 1)
        self.assertEqual(person.name, "Name1")

        person = mock.Person()
        person.name = "Name2"
        person.save()

        self.assertEqual(person.identifier, 2)
        self.assertEqual(person.name, "Name2")

        person = mock.Person()
        person.name = "Name3"
        person.save()

        self.assertEqual(person.identifier, 3)
        self.assertEqual(person.name, "Name3")

        person.delete()

        person = mock.Person()
        person.name = "Name4"
        person.save()

        self.assertEqual(person.identifier, 4)
        self.assertEqual(person.name, "Name4")

    def test_ensure_min(self):
        person = mock.Person()
        person.identifier = 10
        person.name = "Name1"
        person.save()

        self.assertEqual(person.identifier, 10)
        self.assertEqual(person.name, "Name1")

        person = mock.Person()
        person.name = "Name2"
        person.save()

        self.assertEqual(person.identifier, 11)
        self.assertEqual(person.name, "Name2")

        person = mock.Person()
        person.name = "Name3"
        person.save()

        self.assertEqual(person.identifier, 12)
        self.assertEqual(person.name, "Name3")

        person = mock.Person()
        person.identifier = 30
        person.name = "Name4"
        person.save()

        self.assertEqual(person.identifier, 30)
        self.assertEqual(person.name, "Name4")

        person = mock.Person()
        person.name = "Name5"
        person.save()

        self.assertEqual(person.identifier, 31)
        self.assertEqual(person.name, "Name5")

    def test_sort(self):
        person = mock.Person()
        person.name = "Name"
        person.save()

        other = mock.Person()
        other.name = "NameOther"
        other.save()

        result = mock.Person.find()

        self.assertEqual(result[0].identifier, person.identifier)
        self.assertEqual(result[1].identifier, other.identifier)

        result = mock.Person.find(sort=[("identifier", -1)])

        self.assertEqual(result[0].identifier, other.identifier)
        self.assertEqual(result[1].identifier, person.identifier)

        result = mock.Person.get(sort=[("identifier", -1)])

        self.assertEqual(result.identifier, other.identifier)

    def test_range(self):
        for index in range(10):
            person = mock.Person()
            person.name = "Name%d" % index
            person.save()

        result = mock.Person.find(limit=5)

        self.assertEqual(len(result), 5)
        self.assertEqual(result[0].name, "Name0")

        result = mock.Person.find(skip=2, limit=5)

        self.assertEqual(len(result), 5)
        self.assertEqual(result[0].name, "Name2")

        result = mock.Person.find(skip=3, limit=20)

        self.assertEqual(len(result), 7)
        self.assertEqual(result[0].name, "Name3")

    def test_references(self):
        person = mock.Person()
        person.name = "Name"

        cat = mock.Cat()
        cat.name = "NameCat"
        cat.save()

        cat_friend = mock.Cat()
        cat_friend.name = "NameCatFriend"
        cat_friend.save()

        cat.friend = cat_friend
        cat.save()

        person.cats = [cat]
        person.save()

        person = mock.Person.get(identifier=1)

        self.assertEqual(person.cats[0].name, "NameCat")

        person.cats = mock.Person.cats["type"]([cat])
        person.save()

        person = mock.Person.get(identifier=1)

        self.assertEqual(person.cats.is_resolved(), False)
        self.assertEqual(person.car, None)
        self.assertEqual(person.cats[0].name, "NameCat")

        person = mock.Person.get(identifier=1, map=True)

        self.assertEqual(isinstance(person, dict), True)
        self.assertEqual(isinstance(person["cats"], list), True)
        self.assertEqual(isinstance(person["cats"][0], int), True)
        self.assertEqual(len(person["cats"]), 1)

        person = mock.Person.get(identifier=1, eager=("cats",))

        self.assertEqual(isinstance(person.cats, appier.References), True)
        self.assertEqual(isinstance(person.cats[0].friend, appier.Reference), True)
        self.assertEqual(person.cats.is_resolved(), True)
        self.assertEqual(person.cats[0].friend.is_resolved(), False)
        self.assertEqual(len(person.cats), 1)
        self.assertEqual(person.cats[0].name, "NameCat")

        person = mock.Person.get(identifier=1, map=True, eager=("cats",))

        self.assertEqual(isinstance(person, dict), True)
        self.assertEqual(isinstance(person["cats"], list), True)
        self.assertEqual(isinstance(person["cats"][0], dict), True)
        self.assertEqual(isinstance(person["cats"], appier.References), False)
        self.assertEqual(
            isinstance(person["cats"][0]["friend"], appier.Reference), False
        )
        self.assertEqual(len(person["cats"]), 1)
        self.assertEqual(person["cats"][0]["name"], "NameCat")
        self.assertEqual(person["cats"][0]["friend"], 2)

        person = mock.Person.get(identifier=1, eager=("cats.friend",))

        self.assertEqual(isinstance(person.cats, appier.References), True)
        self.assertEqual(isinstance(person.cats[0].friend, appier.Reference), True)
        self.assertEqual(person.cats.is_resolved(), True)
        self.assertEqual(person.cats[0].friend.is_resolved(), True)
        self.assertEqual(len(person.cats), 1)
        self.assertEqual(person.cats[0].name, "NameCat")
        self.assertEqual(person.cats[0].friend.name, "NameCatFriend")

        person = mock.Person.get(identifier=1, map=True, eager=("cats.friend",))

        self.assertEqual(isinstance(person, dict), True)
        self.assertEqual(isinstance(person["cats"], list), True)
        self.assertEqual(isinstance(person["cats"][0], dict), True)
        self.assertEqual(isinstance(person["cats"][0]["friend"], dict), True)
        self.assertEqual(isinstance(person["cats"], appier.References), False)
        self.assertEqual(
            isinstance(person["cats"][0]["friend"], appier.Reference), False
        )
        self.assertEqual(person["cats"][0]["name"], "NameCat")
        self.assertEqual(person["cats"][0]["friend"]["name"], "NameCatFriend")

        person = mock.Person.get(identifier=1)

        person.cats = []
        person.save()

        person = mock.Person.get(identifier=1)

        self.assertEqual(len(person.cats), 0)

        person = mock.Person.get(map=True, eager=("cats",))

        self.assertEqual(isinstance(person, dict), True)
        self.assertEqual(isinstance(person["cats"], list), True)
        self.assertEqual(len(person["cats"]), 0)

    def test_eager(self):
        person = mock.Person()
        person.name = "Name"
        person.save()

        car = mock.Car()
        car.name = "Car"
        car.save()

        garage = mock.Garage()
        garage.name = "Garage"
        garage.save()

        address = mock.Address()
        address.street = "Address"
        address.save()

        person = mock.Person.get(identifier=1, eager_l=True)
        person.car = car
        person.save()

        car = mock.Car.get(identifier=1, eager_l=True)
        car.garage = garage
        car.save()

        garage = mock.Garage.get(identifier=1, eager_l=True)
        garage.address = address
        garage.save()

        person = mock.Person.get(identifier=1, eager_l=True)

        self.assertEqual(isinstance(person.car, appier.Reference), True)
        self.assertEqual(person.car.is_resolved(), True)
        self.assertEqual(person.car.name, "Car")
        self.assertEqual(person.car.garage.is_resolved(), True)
        self.assertEqual(person.car.garage.name, "Garage")
        self.assertEqual(person.car.garage.address.is_resolved(), True)
        self.assertEqual(person.car.garage.address.street, "Address")

        person = mock.Person.get(identifier=1, eager_l=False)

        self.assertEqual(isinstance(person.car, appier.Reference), True)
        self.assertEqual(person.car.is_resolved(), False)
        self.assertEqual(person.car.name, "Car")
        self.assertEqual(person.car.garage.is_resolved(), False)
        self.assertEqual(person.car.garage.name, "Garage")
        self.assertEqual(person.car.garage.address.is_resolved(), False)
        self.assertEqual(person.car.garage.address.street, "Address")

        person = mock.Person.get(identifier=1)

        self.assertEqual(isinstance(person.car, appier.Reference), True)
        self.assertEqual(person.car.is_resolved(), False)
        self.assertEqual(person.car.name, "Car")
        self.assertEqual(person.car.garage.is_resolved(), False)
        self.assertEqual(person.car.garage.name, "Garage")
        self.assertEqual(person.car.garage.address.is_resolved(), False)
        self.assertEqual(person.car.garage.address.street, "Address")

        person = mock.Person.get(identifier=1, map=True)

        self.assertEqual(person["car"]["name"], "Car")
        self.assertEqual(person["car"]["garage"]["name"], "Garage")
        self.assertEqual(person["car"]["garage"]["address"]["street"], "Address")

        person = mock.Person.get(identifier=1, eager_l=True)

        person.car.name = "CarChanged"
        person.car.save()

        person = mock.Person.get(identifier=1, eager_l=True)

        self.assertEqual(person.car.name, "CarChanged")

        father = mock.Person()
        father.name = "Father"
        father.save()

        car_father = mock.Car()
        car_father.name = "CarFather"
        car_father.save()

        father.car = car_father
        father.save()

        person.father = father
        person.save()

        person = mock.Person.get(identifier=1, eager_l=True)

        self.assertEqual(isinstance(person.father, appier.Reference), True)
        self.assertEqual(person.father.is_resolved(), False)
        self.assertEqual(person.car.is_resolved(), True)

        person.father.resolve()

        self.assertEqual(person.car.is_resolved(), True)
        self.assertEqual(person.father.is_resolved(), True)
        self.assertEqual(person.father.car.is_resolved(), False)
        self.assertEqual(person.father.name, "Father")

        person.father.car.resolve()

        self.assertEqual(person.father.car.is_resolved(), True)
        self.assertEqual(person.father.car.name, "CarFather")

    def test_eager_batch(self):
        cat_friend = mock.Cat()
        cat_friend.name = "NameCatFriend"
        cat_friend.save()

        cat = mock.Cat()
        cat.name = "NameCat"
        cat.friend = cat_friend
        cat.save()

        cat_other = mock.Cat()
        cat_other.name = "NameCatOther"
        cat_other.friend = cat_friend
        cat_other.save()

        garage = mock.Garage()
        garage.name = "Garage"
        garage.save()

        car = mock.Car()
        car.name = "Car"
        car.garage = garage
        car.save()

        for index in range(3):
            person = mock.Person()
            person.name = "Name%d" % index
            person.car = car
            person.cats = [cat, cat_other]
            person.save()

        person = mock.Person()
        person.name = "NameEmpty"
        person.save()

        operations = []

        def log(self, operation, *args, **kwargs):
            operations.append((self.name, operation))

        _log = appier.data.Collection.log
        appier.data.Collection.log = log

        try:
            persons = mock.Person.find(
                eager=("cats.friend",), map=True, sort=[("identifier", 1)]
            )

            self.assertEqual(len(operations), 3)
            self.assertEqual(len(persons), 4)
            self.assertEqual(persons[0]["cats"][0]["name"], "NameCat")
            self.assertEqual(persons[0]["cats"][0]["friend"]["name"], "NameCatFriend")
            self.assertEqual(persons[2]["cats"][1]["name"], "NameCatOther")
            self.assertEqual(persons[2]["cats"][1]["friend"]["name"], "NameCatFriend")
            self.assertEqual(persons[2]["car"], car.identifier)
            self.assertEqual(persons[3]["cats"], [])

            del operations[:]

            persons = mock.Person.find(eager=("cats", "car"), sort=[("identifier", 1)])

            self.assertEqual(len(operations), 4)
            self.assertEqual(persons[0].cats[0].is_resolved(), True)
            self.assertEqual(persons[0].cats[0].name, "NameCat")
            self.assertEqual(persons[0].cats[0].friend.is_resolved(), False)
            self.assertEqual(persons[2].cats[1].is_resolved(), True)
            self.assertEqual(persons[2].cats[1].name, "NameCatOther")
            self.assertEqual(persons[2].car.is_resolved(), True)
            self.assertEqual(persons[2].car.name, "Car")
            self.assertEqual(persons[2].car.garage.is_resolved(), True)
            self.assertEqual(persons[2].car.garage.name, "Garage")
            self.assertEqual(len(operations), 4)

            del operations[:]

            person = mock.Person.get(name="Name0", eager=("cats",))

            self.assertEqual(len(operations), 2)
            self.assertEqual(person.cats[0].is_resolved(), True)
            self.assertEqual(person.cats[0].name, "NameCat")
            self.assertEqual(person.cats[1].is_resolved(), True)
            self.assertEqual(person.cats[1].name, "NameCatOther")

            del operations[:]

            persons = mock.Person.find(
                eager=("cats", "cats.friend"), sort=[("identifier", 1)]
            )

            self.assertEqual(len(operations), 3)
            self.assertEqual(persons[1].cats[0].friend.is_resolved(), True)
            self.assertEqual(persons[1].cats[0].friend.name, "NameCatFriend")

            cat_other.delete()
            del operations[:]

            persons = mock.Person.find(
                eager=("cats.friend",), map=True, sort=[("identifier", 1)]
            )

            self.assertEqual(len(operations), 6)
            self.assertEqual(persons[0]["cats"][0]["name"], "NameCat")
            self.assertEqual(persons[0]["cats"][0]["friend"]["name"], "NameCatFriend")
            self.assertEqual(persons[0]["cats"][1], None)
            self.assertEqual(persons[2]["cats"][0]["name"], "NameCat")
            self.assertEqual(persons[2]["cats"][1], None)
        finally:
            appier.data.Collection.log = _log

    def test_unresolvable(self):
        person = mock.Person()
        person.name = "Name"
        person.save()

        car = mock.Car()
        car.name = "Car"
        car.save()

        person = mock.Person.get(identifier=1)
        person.car = car
        person.save()

        self.assertEqual(isinstance(person.car, appier.Reference), False)

        person = mock.Person.get(identifier=1)

        self.assertEqual(isinstance(person.car, appier.Reference), True)
        self.assertEqual(person.car.is_resolvable(), True)
        self.assertEqual(person.car == None, False)
        self.assertEqual(person.car.name, "Car")

        car.delete()

        person = mock.Person.get(identifier=1)

        self.assertEqual(isinstance(person.car, appier.Reference), True)
        self.assertEqual(person.car.is_resolvable(), False)
        self.assertEqual(person.car == None, False)

    def test_exists(self):
        person = mock.Person()
        person.name = "Name"

        self.assertEqual(person.exists(), False)

        person.save()

        self.assertEqual(person.exists(), True)

        person = mock.Person.get(name="Name")

        self.assertEqual(person.exists(), True)

        person.delete()

        self.assertEqual(person.exists(), False)

    def test_fill(self):
        first = mock.Person(fill=True)
        second = mock.Person(fill=True)

        self.assertEqual(first.info, {})
        self.assertEqual(second.info, {})
        self.assertNotEqual(id(first.info), id(second.info))

    def test_cast(self):
        self.assertEqual(mock.Person.cast("weight", "70.5"), 70.5)
        self.assertEqual(mock.Person.cast("weight", 70), 70.0)
        self.assertEqual(mock.Person.cast("weight", "nan"), None)
        self.assertEqual(mock.Person.cast("weight", "inf"), None)
        self.assertEqual(mock.Person.cast("weight", "-inf"), None)
        self.assertEqual(mock.Person.cast("weight", float("nan")), None)
        self.assertEqual(mock.Person.cast("weight", float("inf")), None)
        self.assertEqual(mock.Person.cast("weight", "1e309"), None)
        self.assertEqual(mock.Person.cast("weight", "abc"), None)
        self.assertEqual(mock.Person.cast("weight", ""), None)
        self.assertRaises(
            ValueError, lambda: mock.Person.cast("weight", "nan", safe=False)
        )

        self.assertEqual(mock.Person.cast("age", "20"), 20)
        self.assertEqual(mock.Person.cast("age", "abc"), None)
        self.assertEqual(mock.Person.cast("name", "nan"), "nan")

        person = mock.Person.new(model=dict(name="Name", weight="nan"), form=False)
        self.assertEqual(person.name, "Name")
        self.assertEqual(person.weight, None)

        person = mock.Person.new(model=dict(name="Name", weight="70.5"), form=False)
        self.assertEqual(person.weight, 70.5)

    def test_wrap(self):
        person = mock.Person.wrap(dict(name="Person"))
        self.assertEqual(person.name, "Person")

        person = mock.Person.wrap(dict(other="Other"))
        self.assertEqual(person.other, "Other")

    def test_meta(self):
        self.assertEqual(appier.Model._to_meta(str), "string")
        self.assertEqual(appier.Model._to_meta(bool), "bool")
        self.assertEqual(appier.Model._to_meta(list), "list")
        self.assertEqual(appier.Model._to_meta(dict), "map")
        self.assertEqual(appier.Model._to_meta("text"), "text")
        self.assertEqual(appier.Model._to_meta("longtext"), "longtext")
        self.assertEqual(appier.Model._to_meta("longmap"), "longmap")
        self.assertEqual(appier.Model._to_meta(mock.Person.father["type"]), "reference")

    def test_meta_map(self):
        method = appier.model.METAS["map"]

        map = dict(hello="world")
        result = method(map, {})

        self.assertEqual(type(result), str)
        self.assertEqual(result, '{"hello": "world"}')

        map = dict(mundo="olá")

        self.assertEqual(type(result), str)
        self.assertEqual(method(map, {}), '{"mundo": "olá"}')

    def test_meta_longmap(self):
        method = appier.model.METAS["longmap"]

        map = dict(hello="world")
        result = method(map, {})

        self.assertEqual(type(result), str)
        self.assertEqual(result, '{"hello": "world"}')

        map = dict(mundo="olá")

        self.assertEqual(type(result), str)
        self.assertEqual(method(map, {}), '{"mundo": "olá"}')

    def test_is_unset(self):
        person = mock.Person()
        person.name = "Name"
        person.save()

        father = mock.Person()
        father.name = "Father"
        father.save()

        person.father = father
        person.save()

        self.assertEqual(appier.is_unset(person.father), False)
        self.assertEqual(isinstance(person.father, appier.Reference), False)
        self.assertEqual(appier.is_unset(person.car), True)
        self.assertEqual(person.car, None)

        person = person.reload()

        self.assertEqual(appier.is_unset(person.father), False)
        self.assertEqual(isinstance(person.father, appier.Reference), True)
        self.assertEqual(person.father.is_resolved(), True)
        self.assertEqual(appier.is_unset(person.car), True)
        self.assertEqual(person.car, None)

        father.delete()

        person = person.reload()

        self.assertEqual(appier.is_unset(person.father), True)
        self.assertEqual(isinstance(person.father, appier.Reference), True)
        self.assertEqual(person.father.is_resolved(), False)
        self.assertEqual(appier.is_unset(person.car), True)
        self.assertEqual(person.car, None)

    def test_map_v(self):
        person = mock.Person()
        person.name = "Name"

        cat = mock.Cat()
        cat.name = "NameCat"
        cat.save()

        cat_friend = mock.Cat()
        cat_friend.name = "NameCatFriend"
        cat_friend.save()

        cat.friend = cat_friend
        cat.save()

        person.cats = [cat]
        person.save()

        person = mock.Person.get(identifier=1)
        person_m = person.map_v()

        self.assertEqual(len(person.cats), 1)
        self.assertEqual(isinstance(person.cats[0], dict), True)
        self.assertEqual(person.cats[0]["friend"]["name"], "NameCatFriend")
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], dict), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"]["name"], "NameCatFriend")

        person = person.reload()
        person_m = person.map_v(resolve=False)

        self.assertEqual(len(person.cats), 1)
        self.assertEqual(isinstance(person.cats[0], int), 1)
        self.assertEqual(person.cats[0], 1)
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], int), True)
        self.assertEqual(person_m["cats"][0], 1)

        person = mock.Person.get(identifier=1, eager=("cats",))
        person_m = person.map_v(resolve=False)

        self.assertEqual(len(person.cats), 1)
        self.assertEqual(isinstance(person.cats[0], dict), True)
        self.assertEqual(person.cats[0]["friend"], 2)
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], int), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"], 2)

        person = mock.Person.get(identifier=1, eager=("cats",))
        person_m = person.map_v(resolve=False, evaluator="map_v")

        self.assertEqual(len(person.cats), 1)
        self.assertEqual(isinstance(person.cats[0], dict), True)
        self.assertEqual(person.cats[0]["friend"], 2)
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], int), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"], 2)

        person = mock.Person.get(identifier=1, eager=("cats",))
        person_m = person.map_v(clone=True, resolve=False)

        self.assertEqual(isinstance(person.cats, appier.References), True)
        self.assertEqual(person.cats.is_resolved(), True)
        self.assertEqual(isinstance(person.cats[0].friend, appier.Reference), True)
        self.assertEqual(person.cats[0].friend.is_resolved(), False)
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], int), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"], 2)

        person = mock.Person.get(identifier=1, eager=("cats.friend",))
        person_m = person.map_v(resolve=False)

        self.assertEqual(len(person.cats), 1)
        self.assertEqual(isinstance(person.cats[0], dict), True)
        self.assertEqual(person.cats[0]["friend"]["name"], "NameCatFriend")
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], dict), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"]["name"], "NameCatFriend")

        person = mock.Person.get(identifier=1, eager=("cats.friend",))
        person_m = person.map_v(clone=True, resolve=False)

        self.assertEqual(isinstance(person.cats, appier.References), True)
        self.assertEqual(person.cats.is_resolved(), True)
        self.assertEqual(isinstance(person.cats[0].friend, appier.Reference), True)
        self.assertEqual(person.cats[0].friend.is_resolved(), True)
        self.assertEqual(len(person_m["cats"]), 1)
        self.assertEqual(isinstance(person_m["cats"][0], dict), True)
        self.assertEqual(isinstance(person_m["cats"][0]["friend"], dict), True)
        self.assertEqual(person_m["cats"][0]["name"], "NameCat")
        self.assertEqual(person_m["cats"][0]["friend"]["name"], "NameCatFriend")

    def test_clone(self):
        person = mock.Person()
        person.name = "Name"

        person.save()

        self.assertEqual(person.identifier, 1)
        self.assertEqual(person.name, "Name")

        person_c = person.clone()
        person_c.name = "NameC"
        person_c.save()

        self.assertEqual(id(person_c.model), id(person.model))
        self.assertEqual(person_c.model, person.model)
        self.assertEqual(person_c.identifier, 2)
        self.assertEqual(person_c.name, "NameC")

        person_c = person.clone(reset=False)

        self.assertEqual(id(person_c.model), id(person.model))
        self.assertEqual(person_c.model, person.model)
        self.assertEqual(person_c.identifier, 2)
        self.assertEqual(person_c.name, "NameC")

        person_c = person.clone(deep=True)
        person_c.name = "NameC2"
        person_c.save()

        self.assertNotEqual(id(person_c.model), id(person.model))
        self.assertNotEqual(person_c.model, person.model)
        self.assertEqual(person_c.identifier, 3)
        self.assertEqual(person_c.name, "NameC2")

    def test_operation(self):
        @appier.operation(name="Weigh", parameters=(("Weight", "weight", float),))
        def weigh(self, weight):
            return weight

        operation = weigh._operation

        self.assertEqual(operation.cast(["70.5"]), [70.5])
        self.assertEqual(operation.cast(["70.5"], keyword=True), dict(weight=70.5))
        self.assertEqual(operation.cast([""]), [None])
        self.assertRaises(ValueError, lambda: operation.cast(["nan"]))
        self.assertRaises(ValueError, lambda: operation.cast(["-inf"]))
        self.assertRaises(ValueError, lambda: operation.cast(["1e309"]))
        self.assertRaises(ValueError, lambda: operation.cast(["abc"]))
