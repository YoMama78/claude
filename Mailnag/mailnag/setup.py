#!/usr/bin/env python3

# To install Mailnag run this script as root:
# ./setup.py install

from distutils.core import setup
from distutils.cmd import Command
from distutils.log import warn, info, error
from distutils.command.install_data import install_data
from distutils.command.build import build

import sys
import os
import subprocess
import glob
import shutil

from Mailnag.common.dist_cfg import PACKAGE_NAME, APP_VERSION


BUILD_DIR = 'build'
for arg in sys.argv:
	if arg.startswith('--build-base='):
		BUILD_DIR = arg[13:]

BUILD_LOCALE_DIR = os.path.join(BUILD_DIR, 'locale')
BUILD_PATCH_DIR = os.path.join(BUILD_DIR, 'patched')


class BuildData(build):
	def run (self):
		# generate translations
		try:
			rc = subprocess.call('./gen_locales ' + BUILD_LOCALE_DIR, shell = True)
			if (rc != 0):
				if (rc == 1): err = "MKDIR_ERR"
				elif (rc == 2): err = "MSGFMT_ERR"
				else: err = "UNKNOWN_ERR"
				raise Warning("gen_locales returned %d (%s)" % (rc, err))
		except Exception as e:
			error("Building locales failed.")
			error("Error: %s" % str(e))
			sys.exit(1)
		
		# remove patch dir (if existing)
		shutil.rmtree(BUILD_PATCH_DIR, ignore_errors = True)
		# copy mailnag source to build dir for patching purposes
		shutil.copytree('Mailnag/common', os.path.join(BUILD_PATCH_DIR, 'common'))
		
		# Determine the paths Mailnag is *really* going to be installed to
		# (honors --prefix/--root/--user and distro specific install schemes
		# like /usr/local), instead of guessing them.
		inst = self.get_finalized_command('install')
		root = inst.root or ''
		
		def real_path(p):
			# strip a possible staging root (e.g. --root=/tmp/pkg)
			if root and p.startswith(root):
				p = p[len(root):]
			return os.path.normpath('/' + p.lstrip('/'))
		
		data_dir = real_path(inst.install_data)
		bin_dir = real_path(inst.install_scripts)
		lib_dir = os.path.join(real_path(inst.install_lib), 'Mailnag')
		
		# patch paths
		dist_cfg = os.path.join(BUILD_PATCH_DIR, 'common/dist_cfg.py')
		for desktop in ['mailnag.desktop', 'mailnag-config.desktop']:
			self._patch_file(os.path.join('./data', desktop), os.path.join(BUILD_PATCH_DIR, desktop), '/usr/bin/', bin_dir + '/')
		self._patch_file(dist_cfg, dist_cfg, './locale', os.path.join(data_dir, 'share/locale'))
		self._patch_file(dist_cfg, dist_cfg, './data', os.path.join(data_dir, 'share/applications'))
		self._patch_file(dist_cfg, dist_cfg, './Mailnag', lib_dir)
		self._patch_file(dist_cfg, dist_cfg, "'.'", "'%s'" % bin_dir)
		build.run (self)


	def _patch_file(self, infile, outfile, orig, replaced):
		with open(infile, 'r') as f:
			strn = f.read()
			strn = strn.replace(orig, replaced)
		with open(outfile, 'w') as f:
			f.write(strn)


class InstallData(install_data):
	def run (self):
		self._add_locale_data()
		self._add_icon_data()
		install_data.run (self)
	
	
	def _add_locale_data(self):
		for root, dirs, files in os.walk(BUILD_LOCALE_DIR):
			for file in files:
				src_path = os.path.join(root, file)
				dst_path = os.path.join('share/locale', os.path.dirname(src_path[len(BUILD_LOCALE_DIR)+1:]))
				self.data_files.append((dst_path, [src_path]))
	
	def _add_icon_data(self):
		for root, dirs, files in os.walk('data/icons'):
			for file in files:
				src_path = os.path.join(root, file)
				dst_path = os.path.join('share/icons', os.path.dirname(src_path[len('data/icons')+1:]))
				self.data_files.append((dst_path, [src_path]))


class Uninstall(Command):
	def run (self):
		# TODO
		pass


setup(name=PACKAGE_NAME,
	version=APP_VERSION,
	description='An extensible mail notification daemon',
	author='Patrick Ulbrich',
	author_email='zulu99@gmx.net',
	url='https://github.com/pulb/mailnag',
	license='GNU GPL2',
	package_dir = {'Mailnag.common' : os.path.join(BUILD_PATCH_DIR, 'common')},
	packages=['Mailnag', 'Mailnag.common', 'Mailnag.configuration', 'Mailnag.daemon', 'Mailnag.backends', 'Mailnag.plugins'],
	scripts=['mailnag', 'mailnag-config'],
	data_files=[('share/mailnag', glob.glob('data/*.ui')),
		('share/mailnag', ['data/mailnag.ogg']),
		('share/mailnag', ['data/mailnag.png']),
		('share/metainfo', ['data/mailnag.appdata.xml']),
		('share/applications', [os.path.join(BUILD_PATCH_DIR, 'mailnag.desktop'), os.path.join(BUILD_PATCH_DIR, 'mailnag-config.desktop')])],
	cmdclass={'build': BuildData, 
			'install_data': InstallData,
			'uninstall': Uninstall}
	)
