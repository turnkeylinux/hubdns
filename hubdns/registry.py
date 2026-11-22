# the registry is implemented as a virtual object with properties that are
# mapped directly to files.
# 
# Copyright (c) 2010 Liraz Siri <liraz@turnkeylinux.org>
# 
# This file is part of TKLBAM (TurnKey GNU/Linux Backup and Migration).
# 
# TKLBAM is open source software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation; either version 3 of
# the License, or (at your option) any later version.
# 

import fcntl
import os
import tempfile
from os.path import *

import paths
from attrdict import AttrDict

class UNDEFINED:
    pass

class _Registry(object):
    class Paths(paths.Paths):
        files = ['sub_apikey', 'fqdn', 'assignment_lock']

    def __init__(self, path=None):
        if path is None:
            path = os.environ.get('HUBDNS_REGISTRY', '/var/lib/hubdns')

        if not exists(path):
            os.makedirs(path)
            os.chmod(path, 0o700)

        self.path = self.Paths(path)

    @staticmethod
    def _file_str(path, s=UNDEFINED):
        if s is UNDEFINED:
            if not exists(path):
                return None

            with open(path, 'r') as fob:
                return fob.read().rstrip()

        else:
            if s is None:
                if exists(path):
                    os.remove(path)
            else:
                descriptor, temporary = tempfile.mkstemp(dir=dirname(path))
                try:
                    with os.fdopen(descriptor, 'w') as fob:
                        fob.write(s + '\n')
                    os.replace(temporary, path)
                finally:
                    if exists(temporary):
                        os.unlink(temporary)

    @classmethod
    def _file_tuple(cls, path, t=UNDEFINED):
        if t and t is not UNDEFINED:
            t = "\n".join([ str(v) for v in t ])

        retval = cls._file_str(path, t)
        if retval:
            return tuple(retval.split('\n'))

    @classmethod
    def _file_dict(cls, path, d=UNDEFINED):
        if d and d is not UNDEFINED:
            d = "\n".join([ "%s=%s" % (k, v) for k, v in list(d.items()) ])

        retval = cls._file_str(path, d)
        if retval:
            return AttrDict([ v.split("=", 1) for v in retval.split("\n") ])

    def sub_apikey(self, val=UNDEFINED):
        return self._file_str(self.path.sub_apikey, val)
    sub_apikey = property(sub_apikey, sub_apikey)

    def fqdn(self, val=UNDEFINED):
        return self._file_str(self.path.fqdn, val)
    fqdn = property(fqdn, fqdn)

    def set_assignment(self, subkey, fqdn):
        with open(self.path.assignment_lock, 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.sub_apikey = subkey
            self.fqdn = fqdn

    def update_hostname(self, subkey, previous_name, hostname):
        with open(self.path.assignment_lock, 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if (self.sub_apikey, self.fqdn) == (subkey, previous_name):
                self.fqdn = hostname


registry = _Registry()
