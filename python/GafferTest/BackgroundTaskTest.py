##########################################################################
#
#  Copyright (c) 2018, Image Engine Design Inc. All rights reserved.
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions are
#  met:
#
#      * Redistributions of source code must retain the above
#        copyright notice, this list of conditions and the following
#        disclaimer.
#
#      * Redistributions in binary form must reproduce the above
#        copyright notice, this list of conditions and the following
#        disclaimer in the documentation and/or other materials provided with
#        the distribution.
#
#      * Neither the name of John Haddon nor the names of
#        any other contributors to this software may be used to endorse or
#        promote products derived from this software without specific prior
#        written permission.
#
#  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
#  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
#  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
#  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
#  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
#  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
#  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
#  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
#  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
#  NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
#  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
##########################################################################

import functools
import os
import subprocess
import threading
import time
import unittest

import IECore

import Gaffer
import GafferTest

class BackgroundTaskTest( GafferTest.TestCase ) :

	def setUp( self ) :

		GafferTest.TestCase.setUp( self )

		self.__legacyCancellation = os.environ.get( "GAFFER_BACKGROUNDTASK_LEGACY_CANCELLATION" ) == "1"

	def testManualCancellation( self ) :

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()

		def f( canceller ) :

			s["n"]["sum"].getValue()
			while True :
				IECore.Canceller.check( canceller )

		t = Gaffer.BackgroundTask( s["n"]["sum"], f )
		t.cancelAndWait()

		self.assertEqual( t.status(), t.Status.Cancelled )

	def testGraphEditCancellation( self ) :

		operations = []

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()
		c = s["n"].plugSetSignal().connect(
			lambda plug : operations.append( "set" ),
			scoped = True
		)

		def f( canceller ) :

			operations.append( "background" )
			with self.assertRaises( IECore.Cancelled ) :
				while True :
					s["n"]["sum"].getValue()
					IECore.Canceller.check( canceller )

		s["n"]["op1"].setValue( 10 )
		t = Gaffer.BackgroundTask( s["n"]["sum"], f )
		time.sleep( 0.01 ) # Give task a chance to start before we cancel it
		s["n"]["op1"].setValue( 20 )

		self.assertEqual( operations, [ "set", "background", "set" ] )

	def testUndoRedoCancellation( self ) :

		operations = []

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()
		with Gaffer.UndoScope( s ) :
			s["n"]["op1"].setValue( 10 )

		def f( canceller ) :

			operations.append( "background" )
			with self.assertRaises( IECore.Cancelled ) :
				while True :
					s["n"]["sum"].getValue()
					IECore.Canceller.check( canceller )

		c = s["n"].plugSetSignal().connect(
			lambda plug : operations.append( "undo" ),
			scoped = True
		)
		t = Gaffer.BackgroundTask( s["n"]["sum"], f )
		time.sleep( 0.01 ) # Give task a chance to start before we cancel it
		s.undo()

		self.assertEqual( operations, [ "background", "undo" ] )

		del operations[:]
		c = s["n"].plugSetSignal().connect(
			lambda plug : operations.append( "redo" ),
			scoped = True
		)
		t = Gaffer.BackgroundTask( s["n"]["sum"], f )
		time.sleep( 0.01 ) # Give task a chance to start before we cancel it
		s.redo()

		self.assertEqual( operations, [ "background", "redo" ] )

	def testExceptionHandling( self ) :

		def f( canceller ) :

			raise RuntimeError( "Oops!" )

		originalMessageHandler = IECore.MessageHandler.getDefaultHandler()
		mh = IECore.CapturingMessageHandler()
		IECore.MessageHandler.setDefaultHandler( mh )

		try :
			t = Gaffer.BackgroundTask( None, f )
			t.wait()
		finally :
			IECore.MessageHandler.setDefaultHandler( originalMessageHandler )

		self.assertEqual( len( mh.messages ), 1 )
		self.assertEqual( mh.messages[0].level, IECore.Msg.Level.Error )
		self.assertEqual( mh.messages[0].context, "BackgroundTask" )
		self.assertIn( "Oops!", mh.messages[0].message )
		self.assertEqual( t.status(), t.Status.Errored )

	def testScriptNodeLifetime( self ) :

		def f( canceller, plug ) :

			while True :
				self.assertIsNotNone( plug.ancestor( Gaffer.ScriptNode ) )
				self.assertEqual( plug.getValue(), 0 )
				IECore.Canceller.check( canceller )

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()

		t = Gaffer.BackgroundTask( s["n"]["sum"], functools.partial( f, plug = s["n"]["sum"] ) )

		# Drop our reference to the script, and sleep for
		# a bit to demonstrate that the background task can
		# still operate.
		del s
		time.sleep( 0.25 )

		# Cancel the task. This should drop the final reference
		# to the script.
		t.cancelAndWait()

	def testScriptNodeRemovalCancellation( self ) :

		def f( canceller ) :

			while True :
				IECore.Canceller.check( canceller )

		a = Gaffer.ApplicationRoot()
		a["scripts"]["s"] = Gaffer.ScriptNode()
		a["scripts"]["s"]["n"] = GafferTest.AddNode()

		# If not cancelled, this task will spin forever.
		t = Gaffer.BackgroundTask( a["scripts"]["s"]["n"]["sum"], f )
		# But removing the script from the application should cancel it.
		del a["scripts"]["s"]
		t.wait()

	def testMetadataChangesDontCancel( self ) :

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()

		operations = []

		def f( canceller ) :

			while True :
				try :
					IECore.Canceller.check( canceller )
				except IECore.Cancelled :
					operations.append( "cancellation received" )
					return

		t = Gaffer.BackgroundTask( s["n"]["sum"], f )
		Gaffer.Metadata.registerValue( s["n"], "test", 10 )
		Gaffer.Metadata.registerValue( s["n"]["sum"], "test", 10 )

		time.sleep( 0.25 )
		operations.append( "requesting explicit cancellation" )
		t.cancelAndWait()

		self.assertEqual( operations, [ "requesting explicit cancellation", "cancellation received" ] )

	def testWaitFor( self ) :

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()

		def f( canceller ) :

			while True :
				try :
					IECore.Canceller.check( canceller )
				except IECore.Cancelled :
					return

		t = Gaffer.BackgroundTask( s["n"]["sum"], f )

		startTime = time.time()
		self.assertFalse( t.waitFor( 0.2 ) )
		self.assertGreaterEqual( time.time(), startTime + 0.2 )

		t.cancelAndWait()

	def testDestroyWhileRunning( self ) :

		started = threading.Event()

		def f( canceller ) :

			started.set()
			while True :
				IECore.Canceller.check( canceller )

		# Start task and wait for it to be running
		task = Gaffer.BackgroundTask( None, f )
		started.wait()

		# Destroy task. This will cancel it via `canceller`,
		# and wait for it to return. If we don't release the
		# GIL while doing that then it'll never be able to
		# check for cancellation, and we'll deadlock.
		del task

	def testUpstreamDependencies( self ) :

		s = Gaffer.ScriptNode()
		s["upstream"] = GafferTest.AddNode()
		s["subject"] = GafferTest.AddNode()
		s["subject"]["op1"].setInput( s["upstream"]["sum"] )
		s["downstream"] = GafferTest.AddNode()
		s["downstream"]["op1"].setInput( s["subject"]["sum"] )
		s["unrelated"] = GafferTest.AddNode()

		def f( canceller ) :

			while True :
				IECore.Canceller.check( canceller )

		def increment( plug ) :

			plug.setValue( plug.getValue() + 1 )

		def assertCancellation( edit, dependencies, cancelled ) :

			t = Gaffer.BackgroundTask( s["subject"]["sum"], f, dependencies )
			edit()
			if cancelled :
				self.assertEqual( t.status(), t.Status.Cancelled )
			else :
				self.assertIn( t.status(), { t.Status.Pending, t.Status.Running } )
			t.cancelAndWait()

		Dependencies = Gaffer.BackgroundTask.Dependencies

		for plug, isUpstream in [
			( s["upstream"]["op1"], True ),
			( s["subject"]["op2"], True ),
			( s["downstream"]["op2"], False ),
			( s["unrelated"]["op1"], False ),
		] :

			# Tasks depending on the ScriptNode are cancelled by any edit.
			assertCancellation( lambda : increment( plug ), Dependencies.ScriptNode, cancelled = True )

			# Tasks declaring upstream dependencies aren't cancelled by edits to unrelated or downstream plugs.
			assertCancellation( lambda : increment( plug ), Dependencies.Upstream, cancelled = isUpstream or self.__legacyCancellation )

			with Gaffer.UndoScope( s ) :
				increment( plug )
			assertCancellation( s.undo, Dependencies.Upstream, cancelled = isUpstream or self.__legacyCancellation )

		# Other edits still cancel tasks declaring upstream dependencies.
		assertCancellation( lambda : s["unrelated"]["op1"].setInput( s["upstream"]["sum"] ), Dependencies.Upstream, cancelled = True )
		assertCancellation( lambda : s.addChild( GafferTest.AddNode() ), Dependencies.Upstream, cancelled = True )

	def testCompoundPlugDependencies( self ) :

		s = Gaffer.ScriptNode()
		s["upstream"] = Gaffer.Node()
		s["upstream"]["user"]["v"] = Gaffer.V3fPlug()
		s["upstream"]["user"]["unrelated"] = Gaffer.V3fPlug()
		s["subject"] = Gaffer.Node()
		s["subject"]["user"]["v"] = Gaffer.V3fPlug()
		s["subject"]["user"]["v"].setInput( s["upstream"]["user"]["v"] )
		s["unrelated"] = Gaffer.Node()
		s["unrelated"]["user"]["v"] = Gaffer.V3fPlug()

		def f( canceller ) :

			while True :
				IECore.Canceller.check( canceller )

		def assertCancellation( plug, dependencies, cancelled ) :

			t = Gaffer.BackgroundTask( s["subject"]["user"]["v"], f, dependencies )

			plug.setValue( plug.getValue() + 1 )
			if cancelled :
				self.assertEqual( t.status(), t.Status.Cancelled )
			else :
				self.assertIn( t.status(), { t.Status.Pending, t.Status.Running } )
			t.cancelAndWait()

		for plug, isUpstream in [
			( s["upstream"]["user"]["unrelated"]["x"], False ),
			( s["upstream"]["user"]["v"]["x"], True ),
			( s["unrelated"]["user"]["v"]["x"], False ),
		] :
			for dependencies in [
				Gaffer.BackgroundTask.Dependencies.ScriptNode,
				Gaffer.BackgroundTask.Dependencies.Upstream
			] :
				assertCancellation(
					plug, dependencies,
					cancelled = dependencies == Gaffer.BackgroundTask.Dependencies.ScriptNode or isUpstream or self.__legacyCancellation
				)

	def testPlugSetHandlerDependencies( self ) :

		s = Gaffer.ScriptNode()
		s["upstream"] = GafferTest.AddNode()
		s["subject"] = GafferTest.AddNode()
		s["subject"]["op1"].setInput( s["upstream"]["sum"] )
		s["downstream"] = GafferTest.AddNode()
		s["downstream"]["op1"].setInput( s["subject"]["sum"] )
		s["unrelated"] = GafferTest.AddNode()

		def f( canceller ) :

			while True :
				IECore.Canceller.check( canceller )

		def assertCancellation( plugToSet, dependencies, cancelled ) :

			def plugSet( plug ) :

				if plug.isSame( s["unrelated"]["op1"] ) :
					plugToSet.setValue( plugToSet.getValue() + 1 )

			c = s["unrelated"].plugSetSignal().connect( plugSet, scoped = True )

			t = Gaffer.BackgroundTask( s["subject"]["sum"], f, dependencies )

			s["unrelated"]["op1"].setValue( s["unrelated"]["op1"].getValue() + 1 )
			if cancelled :
				self.assertEqual( t.status(), t.Status.Cancelled )
			else :
				self.assertIn( t.status(), { t.Status.Pending, t.Status.Running } )
			t.cancelAndWait()

		for plug, isUpstream in [
			( s["upstream"]["op1"], True ),
			( s["subject"]["op2"], True ),
			( s["downstream"]["op2"], False ),
			( s["unrelated"]["op2"], False ),
		] :
			for dependencies in [
				Gaffer.BackgroundTask.Dependencies.ScriptNode,
				Gaffer.BackgroundTask.Dependencies.Upstream
			] :
				assertCancellation(
					plug, dependencies,
					cancelled = dependencies == Gaffer.BackgroundTask.Dependencies.ScriptNode or isUpstream or self.__legacyCancellation
				)

	@unittest.skipIf( os.environ.get( "GAFFER_BACKGROUNDTASK_LEGACY_CANCELLATION" ) == "1", "Legacy Cancellation Already Set" )
	def testLegacyCancellation( self ) :

		env = Gaffer.environment()
		env["GAFFER_BACKGROUNDTASK_LEGACY_CANCELLATION"] = "1"
		try :
			subprocess.check_output(
				[ str( Gaffer.executablePath() ), "test", "GafferTest.BackgroundTaskTest" ],
				env = env, stderr = subprocess.STDOUT
			)
		except subprocess.CalledProcessError as e :
			self.fail( e.output )
