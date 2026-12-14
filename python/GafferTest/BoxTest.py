##########################################################################
#
#  Copyright (c) 2013-2015, Image Engine Design Inc. All rights reserved.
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

import collections
import os
import pathlib

import imath

import IECore

import Gaffer
import GafferTest

class BoxTest( GafferTest.TestCase ) :

	def testSerialisation( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["n1"] = GafferTest.AddNode()
		s["b"]["n2"] = GafferTest.AddNode()
		s["b"]["n2"]["op1"].setInput( s["b"]["n1"]["sum"] )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertTrue( s2["b"]["n2"]["op1"].getInput().isSame( s2["b"]["n1"]["sum"] ) )

	def testCreate( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n4"] = GafferTest.AddNode()

		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n2"]["op2"].setInput( s["n1"]["sum"] )

		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		s["n4"]["op1"].setInput( s["n3"]["sum"] )
		s["n4"]["op2"].setInput( s["n3"]["sum"] )

		def assertPreConditions() :

			self.assertTrue( "Box" not in s )

			self.assertTrue( s["n2"]["op1"].getInput().isSame( s["n1"]["sum"] ) )
			self.assertTrue( s["n2"]["op2"].getInput().isSame( s["n1"]["sum"] ) )

			self.assertTrue( s["n3"]["op1"].getInput().isSame( s["n2"]["sum"] ) )

			self.assertTrue( s["n4"]["op1"].getInput().isSame( s["n3"]["sum"] ) )
			self.assertTrue( s["n4"]["op2"].getInput().isSame( s["n3"]["sum"] ) )

		assertPreConditions()

		with Gaffer.UndoScope( s ) :
			b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n2"], s["n3"] ] ) )

		def assertPostConditions() :

			self.assertTrue( isinstance( b, Gaffer.Box ) )
			self.assertTrue( b.parent().isSame( s ) )

			self.assertTrue( "n2" not in s )
			self.assertTrue( "n3" not in s )

			self.assertTrue( "n2" in b )
			self.assertTrue( "n3" in b )

			self.assertTrue( b["n3"]["op1"].getInput().isSame( b["n2"]["sum"] ) )

			self.assertTrue( b["n2"]["op1"].getInput().node().isSame( b ) )
			self.assertTrue( b["n2"]["op2"].getInput().node().isSame( b ) )

			self.assertTrue( b["n2"]["op1"].getInput().getInput().isSame( s["n1"]["sum"] ) )
			self.assertTrue( b["n2"]["op2"].getInput().getInput().isSame( s["n1"]["sum"] ) )
			self.assertTrue( b["n2"]["op1"].getInput().isSame( b["n2"]["op2"].getInput() ) )

			self.assertTrue( s["n4"]["op1"].getInput().node().isSame( b ) )
			self.assertTrue( s["n4"]["op2"].getInput().node().isSame( b ) )

			self.assertTrue( s["n4"]["op1"].getInput().isSame( s["n4"]["op2"].getInput() ) )

		assertPostConditions()

		s.undo()
		assertPreConditions()

		s.redo()
		assertPostConditions()

	def testCreateWithScriptSelection( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n4"] = GafferTest.AddNode()

		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n2"]["op2"].setInput( s["n1"]["sum"] )

		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		s["n4"]["op1"].setInput( s["n3"]["sum"] )
		s["n4"]["op2"].setInput( s["n3"]["sum"] )

		s.selection().add( [ s["n2"], s["n3"] ] )

		b = Gaffer.Box.create( s, s.selection() )

	def testCreateWithScriptSelectionReversed( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n4"] = GafferTest.AddNode()

		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n2"]["op2"].setInput( s["n1"]["sum"] )

		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		s["n4"]["op1"].setInput( s["n3"]["sum"] )
		s["n4"]["op2"].setInput( s["n3"]["sum"] )

		s.selection().add( [ s["n3"], s["n2"] ] )

		b = Gaffer.Box.create( s, s.selection() )

	def testCompute( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n4"] = GafferTest.AddNode()

		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n2"]["op2"].setInput( s["n1"]["sum"] )

		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		s["n4"]["op1"].setInput( s["n3"]["sum"] )
		s["n4"]["op2"].setInput( s["n3"]["sum"] )

		s["n1"]["op1"].setValue( 2 )
		s["n3"]["op2"].setValue( 3 )

		self.assertEqual( s["n1"]["sum"].getValue(), 2 )
		self.assertEqual( s["n2"]["sum"].getValue(), 4 )
		self.assertEqual( s["n3"]["sum"].getValue(), 7 )
		self.assertEqual( s["n4"]["sum"].getValue(), 14 )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n2"], s["n3"] ] ) )

		self.assertEqual( s["n1"]["sum"].getValue(), 2 )
		self.assertEqual( s["Box"]["n2"]["sum"].getValue(), 4 )
		self.assertEqual( s["Box"]["n3"]["sum"].getValue(), 7 )
		self.assertEqual( s["n4"]["sum"].getValue(), 14 )

	def testCreateWithNodesWithInternalConnections( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = Gaffer.Node()
		s["n3"] = GafferTest.AddNode()

		s["n2"]["in"] = Gaffer.IntPlug()
		s["n2"]["out"] = Gaffer.IntPlug( direction = Gaffer.Plug.Direction.Out )
		s["n2"]["__in"] = Gaffer.IntPlug()
		s["n2"]["__out"] = Gaffer.IntPlug( direction = Gaffer.Plug.Direction.Out )


		s["n2"]["in"].setInput( s["n1"]["sum"] )
		s["n2"]["out"].setInput( s["n2"]["in"] ) # internal shortcut connection
		s["n2"]["__in"].setInput( s["n2"]["__out"] ) # internal input connection
		s["n3"]["op1"].setInput( s["n2"]["out"] )

		s.selection().add( s["n2"] )
		b = Gaffer.Box.create( s, s.selection() )

		self.assertEqual( len( b ), 4 ) # the user plug, one child node, an in plug and an out plug

		self.assertTrue( b["n2"]["in"].getInput().isSame( b["in"] ) )
		self.assertTrue( b["in"].getInput().isSame( s["n1"]["sum"] ) )

		self.assertTrue( b["n2"]["out"].getInput().isSame( b["n2"]["in"] ) )
		self.assertTrue( s["n3"]["op1"].getInput().isSame( b["out"] ) )

	def testSerialisationOfCreatedResult( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n4"] = GafferTest.AddNode()

		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n2"]["op2"].setInput( s["n1"]["sum"] )

		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		s["n4"]["op1"].setInput( s["n3"]["sum"] )
		s["n4"]["op2"].setInput( s["n3"]["sum"] )

		Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n2"], s["n3"] ] ) )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertTrue( isinstance( s2["Box"], Gaffer.Box ) )

		self.assertTrue( "n2" not in s2 )
		self.assertTrue( "n3" not in s2 )

		self.assertTrue( "n2" in s2["Box"] )
		self.assertTrue( "n3" in s2["Box"] )

		self.assertTrue( s2["Box"]["n3"]["op1"].getInput().isSame( s2["Box"]["n2"]["sum"] ) )

		self.assertTrue( s2["Box"]["n2"]["op1"].getInput().node().isSame( s2["Box"] ) )
		self.assertTrue( s2["Box"]["n2"]["op2"].getInput().node().isSame( s2["Box"] ) )

		self.assertTrue( s2["Box"]["n2"]["op1"].getInput().getInput().isSame( s2["n1"]["sum"] ) )
		self.assertTrue( s2["Box"]["n2"]["op2"].getInput().getInput().isSame( s2["n1"]["sum"] ) )
		self.assertTrue( s2["Box"]["n2"]["op1"].getInput().isSame( s2["Box"]["n2"]["op2"].getInput() ) )

		self.assertTrue( s2["n4"]["op1"].getInput().node().isSame( s2["Box"] ) )
		self.assertTrue( s2["n4"]["op2"].getInput().node().isSame( s2["Box"] ) )

		self.assertTrue( s2["n4"]["op1"].getInput().isSame( s2["n4"]["op2"].getInput() ) )

	def testSelection( self ) :

		s = Gaffer.ScriptNode()

		s["n"] = Gaffer.Node()
		s["b"] = Gaffer.Box()
		s["b"]["n"] = Gaffer.Node()

		s.selection().add( s["n"] )
		s.selection().add( s["b"]["n"] )

		self.assertTrue( s["n"] in s.selection() )
		self.assertTrue( s["b"]["n"] in s.selection() )

	def testDeletedNodesAreUnselected( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = Gaffer.Node()
		s["n2"] = Gaffer.Node()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"], s["n2"] ] ) )

		s.selection().add( b["n1"] )
		s.selection().add( b["n2"] )

		self.assertEqual( len( s.selection() ), 2 )

		n1 = b["n1"]
		del b["n1"]

		self.assertTrue( b["n2"] in s.selection() )
		self.assertFalse( n1 in s.selection() )
		self.assertEqual( len( s.selection() ), 1 )

	class DerivedBox( Gaffer.Box ) :

		def __init__( self, name = "DerivedBox" ) :

			Gaffer.Box.__init__( self, name )

	IECore.registerRunTimeTyped( DerivedBox )

	def testDerivingInPython( self ) :

		# check that the typeid can be seen from the C++ side.

		b = self.DerivedBox()
		b["c"] = Gaffer.Node()

		a = b["c"].ancestor( self.DerivedBox )
		self.assertTrue( a.isSame( b ) )

		# check that adding the node to a script and getting
		# it back gives the same object, with the correct
		# typeids etc.

		s = Gaffer.ScriptNode()
		s["b"] = b

		self.assertTrue( s["b"] is b )
		self.assertEqual( s["b"].typeId(), self.DerivedBox.staticTypeId() )
		self.assertEqual( s["b"].typeName(), self.DerivedBox.staticTypeName() )

	def testNesting( self ) :

		s = Gaffer.ScriptNode()

		s["a1"] = GafferTest.AddNode()
		s["a2"] = GafferTest.AddNode()
		s["a2"]["op1"].setInput( s["a1"]["sum"] )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["a1"], s["a2"] ] ) )
		# we're not expecting any extra plugs on the box, because the enclosed network
		# had no external connections.
		self.assertEqual( b.keys(), Gaffer.Box().keys() + [ "a1", "a2" ] )

		b2 = Gaffer.Box.create( s, Gaffer.StandardSet( [ b ] ) )
		self.assertTrue( b.parent().isSame( b2 ) )
		# likewise here, the enclosed network had no external connections so the
		# box should have no additional children other than the nested box.
		self.assertEqual( b2.keys(), Gaffer.Box().keys() + [ b.getName() ] )

	def testMetadata( self ) :

		s = Gaffer.ScriptNode()

		s["a1"] = GafferTest.AddNode()
		s["a2"] = GafferTest.AddNode()
		s["a2"]["op1"].setInput( s["a1"]["sum"] )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["a2"] ] ) )

		self.assertEqual( Gaffer.Metadata.value( b["op1"], "description" ), None )

		Gaffer.Metadata.registerValue( b["op1"], "description", "hello" )
		self.assertEqual( Gaffer.Metadata.value( b["op1"], "description" ), "hello" )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertEqual( Gaffer.Metadata.value( s2["Box"]["op1"], "description" ), "hello" )

	def testMetadataSignalling( self ) :

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Random()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["r"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["r"]["floatRange"] )

		cs = GafferTest.CapturingSlot( Gaffer.Metadata.plugValueChangedSignal( b ) )

		Gaffer.Metadata.registerValue( p, "description", "hello" )

		self.assertEqual( len( cs ), 1 )
		self.assertEqual( cs[0], ( p, "description", Gaffer.Metadata.ValueChangedReason.InstanceRegistration ) )

	def testNodeMetadata( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()

		cs = GafferTest.CapturingSlot( Gaffer.Metadata.nodeValueChangedSignal() )

		Gaffer.Metadata.registerValue( s["b"], "description", "aaa" )
		self.assertEqual( Gaffer.Metadata.value( s["b"], "description" ), "aaa" )

		self.assertEqual( len( cs ), 1 )
		self.assertEqual( cs[0], ( Gaffer.Box.staticTypeId(), "description", s["b"] ) )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertEqual( Gaffer.Metadata.value( s["b"], "description" ), "aaa" )

	def testMetadataSignallingIgnoresIdenticalValues( self ) :

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Random()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["r"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["r"]["floatRange"] )

		ncs = GafferTest.CapturingSlot( Gaffer.Metadata.nodeValueChangedSignal( b ) )
		pcs = GafferTest.CapturingSlot( Gaffer.Metadata.plugValueChangedSignal( b ) )

		Gaffer.Metadata.registerValue( b, "description", "t" )
		Gaffer.Metadata.registerValue( p, "description", "tt" )

		self.assertEqual( len( ncs ), 1 )
		self.assertEqual( len( pcs ), 1 )
		self.assertEqual( ncs[0], ( b, "description", Gaffer.Metadata.ValueChangedReason.InstanceRegistration ) )
		self.assertEqual( pcs[0], ( p, "description", Gaffer.Metadata.ValueChangedReason.InstanceRegistration ) )

		Gaffer.Metadata.registerValue( b, "description", "t" )
		Gaffer.Metadata.registerValue( p, "description", "tt" )

		self.assertEqual( len( ncs ), 1 )
		self.assertEqual( len( pcs ), 1 )

		Gaffer.Metadata.registerValue( b, "description", "d" )
		Gaffer.Metadata.registerValue( p, "description", "dd" )

		self.assertEqual( len( ncs ), 2 )
		self.assertEqual( len( pcs ), 2 )
		self.assertEqual( ncs[1], ( b, "description", Gaffer.Metadata.ValueChangedReason.InstanceRegistration ) )
		self.assertEqual( pcs[1], ( p, "description", Gaffer.Metadata.ValueChangedReason.InstanceRegistration ) )

	def testMetadataUndo( self ) :

		s = Gaffer.ScriptNode()
		s["n"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["n"]["op1"] )

		originalBoxDescription = Gaffer.Metadata.value( b, "description" )
		originalPlugDescription = Gaffer.Metadata.value( p, "description" )

		with Gaffer.UndoScope( s ) :
			Gaffer.Metadata.registerValue( b, "description", "d" )
			Gaffer.Metadata.registerValue( p, "description", "dd" )

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), "d" )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), "dd" )

		with Gaffer.UndoScope( s ) :
			Gaffer.Metadata.registerValue( b, "description", "t" )
			Gaffer.Metadata.registerValue( p, "description", "tt" )

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), "t" )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), "tt" )

		s.undo()

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), "d" )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), "dd" )

		s.undo()

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), originalBoxDescription )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), originalPlugDescription )

		s.redo()

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), "d" )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), "dd" )

		s.redo()

		self.assertEqual( Gaffer.Metadata.value( b, "description" ), "t" )
		self.assertEqual( Gaffer.Metadata.value( p, "description" ), "tt" )

	def testDependencyNode( self ) :

		s = Gaffer.ScriptNode()

		# Make a box, and check it's a DependencyNode

		s["b"] = Gaffer.Box()
		self.assertTrue( isinstance( s["b"], Gaffer.DependencyNode ) )
		self.assertTrue( s["b"].isInstanceOf( Gaffer.DependencyNode.staticTypeId() ) )

		s["b"]["n"] = GafferTest.AddNode()
		outPromoted = Gaffer.PlugAlgo.promote( s["b"]["n"]["sum"] )

		# Wire it up to support enabledPlug() and correspondingInput()

		self.assertEqual( s["b"].correspondingInput( outPromoted ), None )
		self.assertEqual( s["b"].enabledPlug(), None )

		inPromoted = Gaffer.PlugAlgo.promote( s["b"]["n"]["op1"] )
		s["b"]["n"]["op2"].setValue( 10 )

		self.assertEqual( s["b"].correspondingInput( outPromoted ), None )
		self.assertEqual( s["b"].enabledPlug(), None )

		s["b"]["enabled"] = Gaffer.BoolPlug()

		self.assertEqual( s["b"].correspondingInput( outPromoted ), None )
		self.assertTrue( s["b"].enabledPlug().isSame( s["b"]["enabled"] ) )

		s["b"]["n"]["enabled"].setInput( s["b"]["enabled"] )

		self.assertTrue( s["b"].enabledPlug().isSame( s["b"]["enabled"] ) )
		self.assertTrue( s["b"].correspondingInput( outPromoted ).isSame( inPromoted ) )

		# Connect it into a network, delete it, and check that we get nice auto-reconnect behaviour

		s["a"] = GafferTest.AddNode()
		inPromoted.setInput( s["a"]["sum"] )

		s["c"] = GafferTest.AddNode()
		s["c"]["op1"].setInput( outPromoted )

		s.deleteNodes( filter = Gaffer.StandardSet( [ s["b"] ] ) )

		self.assertTrue( s["c"]["op1"].getInput().isSame( s["a"]["sum"] ) )

	def testSerialiseChildrenOmitsParentMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["n"] = Gaffer.Node()

		defaultDescription = Gaffer.Metadata.value( s["b"], "description" )
		defaultNodeColor = Gaffer.Metadata.value( s["b"], "nodeGadget:color" )

		Gaffer.Metadata.registerValue( s["b"], "description", "Test description" )
		Gaffer.Metadata.registerValue( s["b"], "nodeGadget:color", imath.Color3f( 1, 0, 0 ) )

		ss = s.serialise( parent = s["b"] )

		s["b2"] = Gaffer.Box()
		s.execute( ss, parent = s["b2"] )

		self.assertTrue( "n" in s["b2"] )
		self.assertEqual( Gaffer.Metadata.value( s["b2"], "description" ), defaultDescription )
		self.assertEqual( Gaffer.Metadata.value( s["b2"], "nodeGadget:color" ), defaultNodeColor )

	def testCreateWithBoxIOInSelection( self ) :

		s = Gaffer.ScriptNode()

		# Make a Box containing BoxIn -> n -> BoxOut

		s["b"] = Gaffer.Box()
		s["b"]["i"] = Gaffer.BoxIn()
		s["b"]["n"] = GafferTest.AddNode()
		s["b"]["o"] = Gaffer.BoxOut()

		s["b"]["i"]["name"].setValue( "op1" )
		s["b"]["i"].setup( s["b"]["n"]["op1"] )
		s["b"]["n"]["op1"].setInput( s["b"]["i"]["out"] )

		s["b"]["o"]["name"].setValue( "sum" )
		s["b"]["o"].setup( s["b"]["n"]["sum"] )
		s["b"]["o"]["in"].setInput( s["b"]["n"]["sum"] )

		# Ask to move all that (including the BoxIOs) into a
		# nested Box. This doesn't really make sense, because
		# the BoxIOs exist purely to build a bridge to the
		# outer parent. So we expect them to remain where they
		# were.

		innerBox = Gaffer.Box.create( s["b"], Gaffer.StandardSet( s["b"].children( Gaffer.Node ) ) )

		self.assertEqual( len( innerBox.children( Gaffer.Node ) ), 1 )
		self.assertTrue( "n" in innerBox )
		self.assertFalse( "n" in s["b"] )
		self.assertTrue( "i" in s["b"] )
		self.assertTrue( "o" in s["b"] )
		self.assertTrue( s["b"]["sum"].source().isSame( innerBox["n"]["sum"] ) )
		self.assertTrue( innerBox["n"]["op1"].source().isSame( s["b"]["op1"] ) )

	def testCreateWithBoxIOPassThroughInSelection( self ) :

		s = Gaffer.ScriptNode()

		# Make a Box containing BoxIn -> n -> BoxOut
		# and BoxIn -> dot -> BoxOut.passThrough

		s["b"] = Gaffer.Box()
		s["b"]["i"] = Gaffer.BoxIn()
		s["b"]["n"] = GafferTest.AddNode()
		s["b"]["o"] = Gaffer.BoxOut()

		s["b"]["i"]["name"].setValue( "op1" )
		s["b"]["i"].setup( s["b"]["n"]["op1"] )
		s["b"]["n"]["op1"].setInput( s["b"]["i"]["out"] )

		s["b"]["dot"] = Gaffer.Dot()
		s["b"]["dot"].setup( s["b"]["n"]["sum"] )
		s["b"]["dot"]["in"].setInput( s["b"]["i"]["out"] )

		s["b"]["o"]["name"].setValue( "sum" )
		s["b"]["o"].setup( s["b"]["n"]["sum"] )
		s["b"]["o"]["in"].setInput( s["b"]["n"]["sum"] )
		s["b"]["o"]["passThrough"].setInput( s["b"]["dot"]["out"] )

		# Ask to move all that (including the BoxIOs) into a
		# nested Box. This doesn't really make sense, because
		# the BoxIOs exist purely to build a bridge to the
		# outer parent. So we expect them to remain where they
		# were.

		innerBox = Gaffer.Box.create( s["b"], Gaffer.StandardSet( s["b"].children( Gaffer.Node ) ) )

		self.assertEqual( len( innerBox.children( Gaffer.Node ) ), 1 )
		self.assertTrue( "n" in innerBox )
		self.assertFalse( "n" in s["b"] )
		self.assertFalse( "dot" in innerBox )
		self.assertTrue( "dot" in s["b"] )
		self.assertTrue( "i" in s["b"] )
		self.assertTrue( "o" in s["b"] )
		self.assertTrue( s["b"]["sum"].source().isSame( innerBox["n"]["sum"] ) )
		self.assertTrue( innerBox["n"]["op1"].source().isSame( s["b"]["op1"] ) )
		self.assertTrue( s["b"]["o"]["passThrough"].source().isSame( s["b"]["i"].promotedPlug() ) )

	def testCanBoxNodesWithInternalNodeNetworkAndHiddenPlug( self ) :

		# if we try to box a node which has an internal node network using a hidden non-serialised
		# input plug then a spurious exception is raised as the Box::create function
		# attempts to promote the __i plug.

		scriptNode = Gaffer.ScriptNode()

		externalNode = Gaffer.Node( "external" )
		scriptNode.addChild( externalNode )

		outPlug = Gaffer.IntPlug( "output", Gaffer.IntPlug.Direction.Out )
		externalNode.addChild( outPlug )

		nodeToBox = Gaffer.Node( "toBox" )
		scriptNode.addChild( nodeToBox )

		nodeIn = Gaffer.IntPlug( "i", Gaffer.IntPlug.Direction.In )
		nodeToBox.addChild( nodeIn )

		nodeIn.setInput( outPlug )

		hiddenIn = Gaffer.IntPlug( "__i", Gaffer.IntPlug.Direction.In, flags = Gaffer.IntPlug.Flags.Default & ~Gaffer.IntPlug.Flags.Serialisable )
		nodeToBox.addChild( hiddenIn )

		childNode = Gaffer.Node()
		nodeToBox.addChild( childNode )

		childIn = Gaffer.IntPlug( "i", Gaffer.IntPlug.Direction.In )
		childNode.addChild( childIn )

		childOut = Gaffer.IntPlug( "o", Gaffer.IntPlug.Direction.Out )
		childNode.addChild( childOut )

		childIn.setInput( nodeIn )
		hiddenIn.setInput( childOut )

		setOfNodesToBox = Gaffer.StandardSet()
		setOfNodesToBox.add( nodeToBox )

		try :
			box = Gaffer.Box.create( scriptNode, setOfNodesToBox )
		except RuntimeError as e :
			self.assertTrue( False, msg = "boxing should not raise an exception here" )

	def testPassThroughCreatedInVersion0_52( self ) :

		s = Gaffer.ScriptNode()
		s["fileName"].setValue( pathlib.Path( __file__ ).parent / "scripts" / "boxPassThroughVersion-0.52.0.0.gfr" )
		s.load()

		def assertPassThrough( script ) :

			self.assertEqual( script["AddTen"]["op1"].getValue(), 0 )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 10 )
			self.assertEqual( script["AddTen"].correspondingInput( script["AddTen"]["sum"] ), script["AddTen"]["op1"] )

			script["AddTen"]["enabled"].setValue( False )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 0 )

			script["AddTen"]["op1"].setValue( 1 )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 1 )

			script["AddTen"]["enabled"].setValue( True )
			script["AddTen"]["op1"].setValue( 0 )

		assertPassThrough( s )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		assertPassThrough( s2 )

	def testAddPassThroughToBoxFromVersion0_52( self ) :

		s = Gaffer.ScriptNode()
		s["fileName"].setValue( pathlib.Path( __file__ ).parent / "scripts" / "boxVersion-0.52.0.0.gfr" )
		s.load()

		# The original Box had no pass-through behaviour defined,
		# and no "enabled" plug. We don't want that to change without
		# user interaction.

		self.assertNotIn( "enabled", s["AddTen"] )
		self.assertEqual( s["AddTen"]["sum"].getValue(), 10 )

		# When the user defines a pass-through for the first time,
		# only then do we want to create the enabled plug and hook
		# everything up.

		s["AddTen"]["BoxOut"]["passThrough"].setInput( s["AddTen"]["BoxIn"]["out"] )

		def assertPassThrough( script ) :

			self.assertIn( "enabled", script["AddTen"] )
			self.assertEqual( script["AddTen"]["enabled"].getValue(), True )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 10 )
			script["AddTen"]["enabled"].setValue( False )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 0 )

			script["AddTen"]["op1"].setValue( 1 )
			self.assertEqual( script["AddTen"]["sum"].getValue(), 1 )

			script["AddTen"]["enabled"].setValue( True )
			script["AddTen"]["op1"].setValue( 0 )

		assertPassThrough( s )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		assertPassThrough( s2 )

	def testComputeNodeCastDoesntRequirePython( self ) :

		class CastChecker( Gaffer.Box ) :

			def __init__( self, name = "CastChecker" ) :

				Gaffer.Box.__init__( self, name )
				self["out"] = Gaffer.IntPlug( direction = Gaffer.Plug.Direction.Out )

			def isInstanceOf( self, typeId ) :

				raise Exception( "Cast to ComputeNode should not require Python" )

		# The call to `dependsOnCompute()` will internally cast to `ComputeNode`
		# in C++. We don't want that to require entry into Python because it is
		# far too costly and the answer can be determined on the C++ side anyway.
		node = CastChecker()
		self.assertFalse( Gaffer.PlugAlgo.dependsOnCompute( node["out"] ) )

	def testLoad( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n2"]["op1"].setInput( s["n1"]["sum"] )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "n1" in s["r"] )
		self.assertTrue( s["r"]["sum"].getInput().isSame( s["r"]["n1"]["sum"] ) )

	def testSerialisation( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		Gaffer.PlugAlgo.promote( b["n1"]["op1"] )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "n1" in s["r"] )
		self.assertTrue( s["r"]["n1"]["op1"].getInput().isSame( s["r"]["op1"] ) )
		self.assertTrue( s["r"]["sum"].getInput().isSame( s["r"]["n1"]["sum"] ) )

		s["r"]["op1"].setValue( 25 )
		self.assertEqual( s["r"]["sum"].getValue(), 25 )

		ss = s.serialise()

		# referenced nodes should be referenced only, and not
		# explicitly mentioned in the serialisation at all.
		self.assertTrue( "AddNode" not in ss )
		# but the values of user plugs should be stored, so
		# they can override the values from the reference.
		self.assertTrue( "\"op1\"" in ss )

		s2 = Gaffer.ScriptNode()
		s2.execute( ss )

		self.assertTrue( "n1" in s2["r"] )
		self.assertTrue( s2["r"]["sum"].getInput().isSame( s2["r"]["n1"]["sum"] ) )
		self.assertEqual( s2["r"]["sum"].getValue(), 25 )

	def testReload( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n3"]["op1"].setInput( s["n2"]["sum"] )
		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n2"] ] ) )
		Gaffer.PlugAlgo.promote( b["n2"]["op2"] )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["n1"] = GafferTest.AddNode()
		s2["n3"] = GafferTest.AddNode()
		s2["n4"] = GafferTest.AddNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		s2["r"]["op1"].setInput( s2["n1"]["sum"] )
		s2["r"]["op2"].setValue( 1001 )
		s2["n3"]["op1"].setInput( s2["r"]["sum"] )
		s2["n4"]["op1"].setInput( s2["r"]["op2"] )

		self.assertTrue( "n2" in s2["r"] )
		self.assertTrue( s2["r"]["n2"]["op1"].getInput().isSame( s2["r"]["op1"] ) )
		self.assertTrue( s2["r"]["n2"]["op2"].getInput().isSame( s2["r"]["op2"] ) )
		self.assertEqual( s2["r"]["op2"].getValue(), 1001 )
		self.assertTrue( s2["r"]["sum"].getInput().isSame( s2["r"]["n2"]["sum"] ) )
		self.assertTrue( s2["r"]["op1"].getInput().isSame( s2["n1"]["sum"] ) )
		self.assertTrue( s2["n3"]["op1"].getInput().isSame( s2["r"]["sum"] ) )
		self.assertTrue( s2["n4"]["op1"].getInput() and s2["n4"]["op1"].getInput().isSame( s2["r"]["op2"] ) )
		originalReferencedNames = s2["r"].keys()

		b["anotherNode"] = GafferTest.AddNode()
		Gaffer.PlugAlgo.promote( b["anotherNode"]["op2"] )
		s.serialiseToFile( self.temporaryDirectory() / "test.grf", b )

		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "n2" in s2["r"] )
		self.assertEqual( set( s2["r"].keys() ), set( originalReferencedNames + [ "anotherNode", "op3" ] ) )
		self.assertTrue( s2["r"]["n2"]["op1"].getInput().isSame( s2["r"]["op1"] ) )
		self.assertTrue( s2["r"]["n2"]["op2"].getInput().isSame( s2["r"]["op2"] ) )
		self.assertEqual( s2["r"]["op2"].getValue(), 1001 )
		self.assertTrue( s2["r"]["anotherNode"]["op2"].getInput().isSame( s2["r"]["op3"] ) )
		self.assertTrue( s2["r"]["sum"].getInput().isSame( s2["r"]["n2"]["sum"] ) )
		self.assertTrue( s2["r"]["op1"].getInput().isSame( s2["n1"]["sum"] ) )
		self.assertTrue( s2["n3"]["op1"].getInput().isSame( s2["r"]["sum"] ) )
		self.assertTrue( s2["n4"]["op1"].getInput() and s2["n4"]["op1"].getInput().isSame( s2["r"]["op2"] ) )

	def testReloadDoesntRemoveCustomPlugs( self ) :

		# plugs unrelated to referencing shouldn't disappear when a reference is
		# reloaded. various parts of the ui might be using them for other purposes.

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n2"]["op1"].setInput( s["n1"]["sum"] )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		s2["r"]["__mySpecialPlug"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )

		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "__mySpecialPlug" in s2["r"] )

	def testLoadScriptWithReference( self ) :

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()
		s["n2"] = GafferTest.AddNode()
		s["n3"] = GafferTest.AddNode()
		s["n2"]["op1"].setInput( s["n1"]["sum"] )
		s["n3"]["op1"].setInput( s["n2"]["sum"] )

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n2"] ] ) )
		Gaffer.PlugAlgo.promote( b["n2"]["op2"] )
		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		s2["a"] = GafferTest.AddNode()

		s2["r"]["op2"].setValue( 123 )
		s2["r"]["op1"].setInput( s2["a"]["sum"] )

		self.assertTrue( "n2" in s2["r"] )
		self.assertTrue( "sum" in s2["r"] )
		self.assertTrue( s2["r"]["op1"].getInput().isSame( s2["a"]["sum"] ) )

		s2["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		s2.save()

		s3 = Gaffer.ScriptNode()
		s3["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		s3.load()

		self.assertEqual( s3["r"].keys(), s2["r"].keys() )
		self.assertEqual( s3["r"]["user"].keys(), s2["r"]["user"].keys() )
		self.assertEqual( s3["r"]["op2"].getValue(), 123 )
		self.assertTrue( s3["r"]["op1"].getInput().isSame( s3["a"]["sum"] ) )

	def testReferenceExportCustomPlugsFromBoxes( self ) :

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		b["myCustomPlug"] = Gaffer.IntPlug()
		b["__invisiblePlugThatShouldntGetExported"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "myCustomPlug" in s2["r"] )
		self.assertTrue( "__invisiblePlugThatShouldntGetExported" not in s2["r"] )

	def testPlugMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["n1"]["op1"] )

		Gaffer.Metadata.registerValue( p, "description", "ppp" )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s2["r"].descendant( p.relativeName( b ) ), "description" ), "ppp" )

		s3 = Gaffer.ScriptNode()
		s3.execute( s2.serialise() )
		self.assertEqual( Gaffer.Metadata.value( s3["r"].descendant( p.relativeName( b ) ), "description" ), "ppp" )

	def testMetadataIsntResaved( self ) :

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["n1"]["op1"] )

		Gaffer.Metadata.registerValue( p, "description", "ppp" )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "description" not in s2.serialise() )

	def testSinglePlugWithMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Plug()

		Gaffer.Metadata.registerValue( s["b"]["p"], "description", "ddd" )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "description" ), "ddd" )

	def testEditPlugMetadata( self ) :

		# Export a box with some metadata

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["n1"]["op1"] )
		p.setName( "p" )

		Gaffer.Metadata.registerValue( p, "test", "referenced" )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		# Reference it, and check it loaded.

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s2["r"]["p"], "test" ), "referenced" )

		# Edit it, and check it overwrote the original.

		Gaffer.Metadata.registerValue( s2["r"]["p"], "test", "edited" )
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["p"], "test" ), "edited" )

		# Save and load the script, and check the edit stays in place.

		s3 = Gaffer.ScriptNode()
		s3.execute( s2.serialise() )
		self.assertEqual( Gaffer.Metadata.value( s3["r"]["p"], "test" ), "edited" )

		# Reload the reference, and check the edit stays in place.

		s3["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( Gaffer.Metadata.value( s3["r"]["p"], "test" ), "edited" )

	def testStaticMetadataRegistrationIsntAnEdit( self ) :

		# Export a box

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["staticMetadataTestPlug"] = Gaffer.IntPlug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# Reference it

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# Make a static metadata registration. Although this will
		# be signalled as a metadata change, it must not be considered
		# to be a metadata edit on the reference, as it does not apply
		# to a specific plug instance.

		Gaffer.Metadata.registerValue( Gaffer.Box, "staticMetadataTestPlug", "test", 10 )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["staticMetadataTestPlug"], "test" ) )

	def testAddPlugMetadata( self ) :

		# Export a box with no metadata

		s = Gaffer.ScriptNode()
		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		p = Gaffer.PlugAlgo.promote( b["n1"]["op1"] )
		p.setName( "p" )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		# Reference it, and check it loaded.

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# Add some metadata to the Reference node (not the reference file)

		Gaffer.Metadata.registerValue( s2["r"]["p"], "test", "added" )
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["p"], "test" ), "added" )

		# Save and load the script, and check the added metadata stays in place.

		s3 = Gaffer.ScriptNode()
		s3.execute( s2.serialise() )
		self.assertEqual( Gaffer.Metadata.value( s3["r"]["p"], "test" ), "added" )

		# Reload the reference, and check the edit stays in place.

		s3["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( Gaffer.Metadata.value( s3["r"]["p"], "test" ), "added" )

	def testReloadWithUnconnectedPlugs( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Plug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( s["r"].keys(), [ "user", "p" ] )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertEqual( s2["r"].keys(), [ "user", "p" ] )

	def testReloadRefreshesMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Plug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "test" ), None )

		Gaffer.Metadata.registerValue( s["b"]["p"], "test", 10 )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "test" ), 10 )

	def testLoadThrowsExceptionsOnError( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["n"] = GafferTest.StringInOutNode()

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		self.addCleanup( setattr, GafferTest, "StringInOutNode", GafferTest.StringInOutNode )
		del GafferTest.StringInOutNode # induce a failure during loading

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()

		with IECore.CapturingMessageHandler() as mh :
			self.assertRaises( Exception, s2["r"].loadReference, self.temporaryDirectory() / "test.grf" )

		self.assertEqual( len( mh.messages ), 2 )
		self.assertTrue( "has no attribute 'StringInOutNode'" in mh.messages[0].message )
		self.assertTrue( "KeyError: 'n'" in mh.messages[1].message )

	def testErrorTolerantLoading( self ) :

		# make a box containing 2 nodes, and export it.

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["s"] = GafferTest.StringInOutNode()
		s["b"]["a"] = GafferTest.AddNode()

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# import it into a script.

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "a" in s2["r"] )
		self.assertTrue( isinstance( s2["r"]["a"], GafferTest.AddNode ) )

		# save that script, and then mysteriously
		# disable GafferTest.StringInOutNode.

		s2["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		s2.save()

		self.addCleanup( setattr, GafferTest, "StringInOutNode", GafferTest.StringInOutNode )
		del GafferTest.StringInOutNode

		# load the script, and check that we could at least
		# load in the other referenced node.

		s3 = Gaffer.ScriptNode()
		s3["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		with IECore.CapturingMessageHandler() as mh :
			s3.load( continueOnError=True )

		self.assertTrue( len( mh.messages ) )

		self.assertTrue( "a" in s3["r"] )
		self.assertTrue( isinstance( s3["r"]["a"], GafferTest.AddNode ) )

	def testDependencyNode( self ) :

		s = Gaffer.ScriptNode()

		# Make a reference, and check it's a DependencyNode

		s["r"] = Gaffer.Box()
		self.assertTrue( isinstance( s["r"], Gaffer.DependencyNode ) )
		self.assertTrue( s["r"].isInstanceOf( Gaffer.DependencyNode.staticTypeId() ) )
		self.assertTrue( isinstance( s["r"], Gaffer.SubGraph ) )
		self.assertTrue( s["r"].isInstanceOf( Gaffer.SubGraph.staticTypeId() ) )

		# create a box with a promoted output:
		s["b"] = Gaffer.Box()
		s["b"]["n"] = GafferTest.AddNode()
		Gaffer.PlugAlgo.promote( s["b"]["n"]["sum"] )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# load onto reference:
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( s["r"].correspondingInput( s["r"]["sum"] ), None )
		self.assertEqual( s["r"].enabledPlug(), None )

		# Wire it up to support enabledPlug() and correspondingInput()
		Gaffer.PlugAlgo.promote( s["b"]["n"]["op1"] )
		s["b"]["n"]["op2"].setValue( 10 )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# reload reference and test:
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( s["r"].correspondingInput( s["r"]["sum"] ), None )
		self.assertEqual( s["r"].enabledPlug(), None )

		# add an enabled plug:
		s["b"]["enabled"] = Gaffer.BoolPlug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# reload reference and test that's now visible via enabledPlug():
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( s["r"].correspondingInput( s["r"]["sum"] ), None )
		self.assertTrue( s["r"].enabledPlug().isSame( s["r"]["enabled"] ) )

		# hook up the enabled plug inside the box:
		s["b"]["n"]["enabled"].setInput( s["b"]["enabled"] )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# reload reference and test that's now visible via enabledPlug():
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertTrue( s["r"].enabledPlug().isSame( s["r"]["enabled"] ) )
		self.assertTrue( s["r"].correspondingInput( s["r"]["sum"] ).isSame( s["r"]["op1"] ) )

		# Connect it into a network, delete it, and check that we get nice auto-reconnect behaviour
		s["a"] = GafferTest.AddNode()
		s["r"]["op1"].setInput( s["a"]["sum"] )

		s["c"] = GafferTest.AddNode()
		s["c"]["op1"].setInput( s["r"]["sum"] )

		s.deleteNodes( filter = Gaffer.StandardSet( [ s["r"] ] ) )

		self.assertTrue( s["c"]["op1"].getInput().isSame( s["a"]["sum"] ) )

	def testPlugFlagsOnReload( self ):

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["s"] = GafferTest.StringInOutNode()
		s["b"]["a"] = GafferTest.AddNode()

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		# import it into a script.

		s2 = Gaffer.ScriptNode()
		s2["r"] = Gaffer.Box()
		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		s2["r"]["__pluggy"] = Gaffer.Plug( flags = Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		s2["r"]["__pluggy"]["int"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		s2["r"]["__pluggy"]["compound"] = Gaffer.Plug( flags = Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		s2["r"]["__pluggy"]["compound"]["int"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )

		self.assertEqual( s2["r"]["__pluggy"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["int"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["compound"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["compound"]["int"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )

		s2["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( s2["r"]["__pluggy"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["int"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["compound"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )
		self.assertEqual( s2["r"]["__pluggy"]["compound"]["int"].getFlags(), Gaffer.Plug.Flags.Dynamic | Gaffer.Plug.Flags.Default )

	def testDefaultValues( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.IntPlug( defaultValue = 1 )
		s["b"]["p"].setValue( 2 )
		s["b"]["c"] = Gaffer.Color3fPlug( defaultValue = imath.Color3f( 1 ) )
		s["b"]["c"].setValue( imath.Color3f( 0.5 ) )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# The value at the time of box export should be ignored,
		# and the box itself should not be modified by the export
		# process.

		self.assertEqual( s["r"]["p"].getValue(), 1 )
		self.assertEqual( s["r"]["p"].defaultValue(), 1 )
		self.assertEqual( s["b"]["p"].defaultValue(), 1 )
		self.assertEqual( s["b"]["p"].getValue(), 2 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 1 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 1 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 1 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.5 ) )

		# And we should be able to save and reload the script
		# and have that still be the case.

		s["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		s.save()
		s.load()

		self.assertEqual( s["r"]["p"].getValue(), 1 )
		self.assertEqual( s["r"]["p"].defaultValue(), 1 )
		self.assertEqual( s["b"]["p"].getValue(), 2 )
		self.assertEqual( s["b"]["p"].defaultValue(), 1 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 1 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 1 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.5 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 1 ) )

		# If we change the default value on the box and reexport,
		# then the reference should pick up the new default, and
		# because no value was authored on the reference, the value
		# should be the same as the default too.

		s["b"]["p"].setValue( 3 )
		s["b"]["p"].resetDefault()
		s["b"]["c"].setValue( imath.Color3f( 0.25 ) )
		s["b"]["c"].resetDefault()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( s["r"]["p"].getValue(), 3 )
		self.assertEqual( s["r"]["p"].defaultValue(), 3 )
		self.assertEqual( s["b"]["p"].getValue(), 3 )
		self.assertEqual( s["b"]["p"].defaultValue(), 3 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 0.25 ) )

		# And that should still hold after saving and reloading the script.

		s.save()
		s.load()
		self.assertEqual( s["r"]["p"].getValue(), 3 )
		self.assertEqual( s["r"]["p"].defaultValue(), 3 )
		self.assertEqual( s["b"]["p"].getValue(), 3 )
		self.assertEqual( s["b"]["p"].defaultValue(), 3 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 0.25 ) )

		# But if the user changes the value on the reference node,
		# it should be kept.

		s["r"]["p"].setValue( 100 )
		s["r"]["c"].setValue( imath.Color3f( 100 ) )

		self.assertEqual( s["r"]["p"].getValue(), 100 )
		self.assertEqual( s["r"]["p"].defaultValue(), 3 )
		self.assertEqual( s["b"]["p"].getValue(), 3 )
		self.assertEqual( s["b"]["p"].defaultValue(), 3 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 100 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 0.25 ) )

		# And a save and load shouldn't change that.

		s.save()
		s.load()

		self.assertEqual( s["r"]["p"].getValue(), 100 )
		self.assertEqual( s["r"]["p"].defaultValue(), 3 )
		self.assertEqual( s["b"]["p"].getValue(), 3 )
		self.assertEqual( s["b"]["p"].defaultValue(), 3 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 100 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 0.25 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 0.25 ) )

		# And now the user has changed a value, only the
		# default value should be updated if we load a new
		# reference.

		s["b"]["p"].setValue( 4 )
		s["b"]["p"].resetDefault()
		s["b"]["c"].setValue( imath.Color3f( 4 ) )
		s["b"]["c"].resetDefault()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( s["r"]["p"].getValue(), 100 )
		self.assertEqual( s["r"]["p"].defaultValue(), 4 )
		self.assertEqual( s["b"]["p"].getValue(), 4 )
		self.assertEqual( s["b"]["p"].defaultValue(), 4 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 100 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 4 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 4 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 4 ) )

		# And a save and load shouldn't change anything.

		s.save()
		s.load()

		self.assertEqual( s["r"]["p"].getValue(), 100 )
		self.assertEqual( s["r"]["p"].defaultValue(), 4 )
		self.assertEqual( s["b"]["p"].getValue(), 4 )
		self.assertEqual( s["b"]["p"].defaultValue(), 4 )

		self.assertEqual( s["r"]["c"].getValue(), imath.Color3f( 100 ) )
		self.assertEqual( s["r"]["c"].defaultValue(), imath.Color3f( 4 ) )
		self.assertEqual( s["b"]["c"].getValue(), imath.Color3f( 4 ) )
		self.assertEqual( s["b"]["c"].defaultValue(), imath.Color3f( 4 ) )

		# And there shouldn't be a single setValue() call in the exported file.

		e = "".join( open( self.temporaryDirectory() / "test.grf", encoding = "utf-8" ).readlines() )
		self.assertTrue( "setValue" not in e )

	def testInternalNodeDefaultValues( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["n"] = Gaffer.Node()
		s["b"]["n"]["p"] = Gaffer.IntPlug( defaultValue = 1, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		s["b"]["n"]["p"].setValue( 2 )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# Nothing at all should have changed about the
		# values and defaults on the internal nodes.

		self.assertEqual( s["r"]["n"]["p"].getValue(), 2 )
		self.assertEqual( s["r"]["n"]["p"].defaultValue(), 1 )

		# And we should be able to save and reload the script
		# and have that still be the case.

		s["fileName"].setValue( self.temporaryDirectory() / "test.gfr" )
		s.save()
		s.load()

		self.assertEqual( s["r"]["n"]["p"].getValue(), 2 )
		self.assertEqual( s["r"]["n"]["p"].defaultValue(), 1 )

	def testNodeMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()

		Gaffer.Metadata.registerValue( s["b"], "description", "Test description" )
		Gaffer.Metadata.registerValue( s["b"], "nodeGadget:color", imath.Color3f( 1, 0, 0 ) )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"], "description" ), "Test description" )
		self.assertEqual( Gaffer.Metadata.value( s["r"], "nodeGadget:color" ), imath.Color3f( 1, 0, 0 ) )

	def testVersionMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"], "serialiser:milestoneVersion" ), Gaffer.About.milestoneVersion() )
		self.assertEqual( Gaffer.Metadata.value( s["r"], "serialiser:majorVersion" ), Gaffer.About.majorVersion() )
		self.assertEqual( Gaffer.Metadata.value( s["r"], "serialiser:minorVersion" ), Gaffer.About.minorVersion() )
		self.assertEqual( Gaffer.Metadata.value( s["r"], "serialiser:patchVersion" ), Gaffer.About.patchVersion() )

		self.assertNotIn( "serialiser:milestoneVersion", Gaffer.Metadata.registeredValues( s["r"], Gaffer.Metadata.RegistrationTypes.InstancePersistent ) )
		self.assertNotIn( "serialiser:majorVersion", Gaffer.Metadata.registeredValues( s["r"], Gaffer.Metadata.RegistrationTypes.InstancePersistent ) )
		self.assertNotIn( "serialiser:minorVersion", Gaffer.Metadata.registeredValues( s["r"], Gaffer.Metadata.RegistrationTypes.InstancePersistent ) )
		self.assertNotIn( "serialiser:patchVersion", Gaffer.Metadata.registeredValues( s["r"], Gaffer.Metadata.RegistrationTypes.InstancePersistent ) )

	def testSerialiseWithoutLoading( self ) :

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Box()

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

	def testUserPlugMetadata( self ) :

		# People should be able to do what they want with the user plug,
		# and anything they do should be serialised appropriately.

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Box()
		s["r"]["user"]["p"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )

		Gaffer.Metadata.registerValue( s["r"]["user"], "testPersistent", 1, persistent = True )
		Gaffer.Metadata.registerValue( s["r"]["user"], "testNonPersistent", 2, persistent = False )

		Gaffer.Metadata.registerValue( s["r"]["user"]["p"], "testPersistent", 3, persistent = True )
		Gaffer.Metadata.registerValue( s["r"]["user"]["p"], "testNonPersistent", 4, persistent = False )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["user"], "testPersistent" ), 1 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["user"], "testNonPersistent" ), 2 )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["user"]["p"], "testPersistent" ), 3 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["user"]["p"], "testNonPersistent" ), 4 )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"], "testPersistent" ), 1 )
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"], "testNonPersistent" ), None )

		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"]["p"], "testPersistent" ), 3 )
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"]["p"], "testNonPersistent" ), None )

	def testNamespaceIsClear( self ) :

		# We need the namespace of the node to be empty, so
		# that people can call plugs anything they want when
		# authoring references.

		r = Gaffer.Box()
		n = Gaffer.Node()
		self.assertEqual( r.keys(), n.keys() )

	def testPlugCalledFileName( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["fileName"] = Gaffer.StringPlug( defaultValue = "iAmUsingThisForMyOwnPurposes" )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( s["r"]["fileName"].getValue(), "iAmUsingThisForMyOwnPurposes" )

	def testFileNameAccessor( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Plug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		self.assertEqual( s["r"].referenceFileName(), None )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( s["r"].referenceFileName(), self.temporaryDirectory() / "test.grf" )

	def testUndo( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Plug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		self.assertEqual( s["r"].referenceFileName(), None )
		self.assertTrue( "p" not in s["r"] )

		State = collections.namedtuple( "State", [ "keys", "fileName" ] )
		states = []
		def referenceChanged( node ) :
			states.append( State( keys = node.keys(), fileName = node.referenceFileName() ) )

		s["r"].referenceChangedSignal().connect( referenceChanged )

		with Gaffer.UndoScope( s ) :
			s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( "p" in s["r"] )
		self.assertEqual( s["r"].referenceFileName(), self.temporaryDirectory() / "test.grf" )
		self.assertTrue( len( states ), 1 )
		self.assertEqual( states[0], State( [ "user", "p" ], self.temporaryDirectory() / "test.grf" ) )

		s.undo()
		self.assertEqual( s["r"].referenceFileName(), None )
		self.assertTrue( "p" not in s["r"] )
		self.assertTrue( len( states ), 2 )
		self.assertEqual( states[1], State( [ "user" ], None ) )

		s.redo()
		self.assertTrue( "p" in s["r"] )
		self.assertEqual( s["r"].referenceFileName(), self.temporaryDirectory() / "test.grf" )
		self.assertTrue( len( states ), 3 )
		self.assertEqual( states[2], State( [ "user", "p" ], self.temporaryDirectory() / "test.grf" ) )

	def testUserPlugsNotReferenced( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["user"]["a"] = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		self.assertTrue( "a" in s["b"]["user"] )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertTrue( "a" not in s["r"]["user"] )

		a = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		b = Gaffer.IntPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		s["r"]["user"]["a"] = a
		s["r"]["user"]["b"] = b
		self.assertTrue( s["r"]["user"]["a"].isSame( a ) )
		self.assertTrue( s["r"]["user"]["b"].isSame( b ) )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertTrue( s["r"]["user"]["a"].isSame( a ) )
		self.assertTrue( s["r"]["user"]["b"].isSame( b ) )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		self.assertTrue( "a" in s2["r"]["user"] )
		self.assertTrue( "b" in s2["r"]["user"] )

	def testCopyPaste( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["a1"] = GafferTest.AddNode()
		s["b"]["a2"] = GafferTest.AddNode()
		s["b"]["a2"]["op1"].setInput( s["b"]["a1"]["sum"] )
		Gaffer.PlugAlgo.promote( s["b"]["a1"]["op1"] )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		s.execute( s.serialise( parent = s["r"], filter = Gaffer.StandardSet( [ s["r"]["a1"], s["r"]["a2"] ] ) ) )

		self.assertTrue( "a1" in s )
		self.assertTrue( "a2" in s )
		self.assertTrue( s["a2"]["op1"].getInput().isSame( s["a1"]["sum"] ) )

	def testReloadWithNestedInputConnections( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["array"] = Gaffer.ArrayPlug( elementPrototype = Gaffer.IntPlug() )
		s["b"]["color"] = Gaffer.Color3fPlug()
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["a"] = GafferTest.AddNode()

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		s["r"]["array"][0].setInput( s["a"]["sum"] )
		s["r"]["array"][1].setInput( s["a"]["sum"] )
		s["r"]["color"]["g"].setInput( s["a"]["sum"] )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( s["r"]["array"][0].getInput().isSame( s["a"]["sum"] ) )
		self.assertTrue( s["r"]["array"][1].getInput().isSame( s["a"]["sum"] ) )
		self.assertTrue( s["r"]["color"]["g"].getInput().isSame( s["a"]["sum"] ) )

	def testReloadWithNestedOutputConnections( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["color"] = Gaffer.Color3fPlug( direction = Gaffer.Plug.Direction.Out )
		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["a"] = GafferTest.AddNode()

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		s["a"]["op1"].setInput( s["r"]["color"]["g"] )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( s["a"]["op1"].getInput().isSame( s["r"]["color"]["g"] ) )

	def testReloadWithBoxIO( self ) :

		s = Gaffer.ScriptNode()

		s["b"] = Gaffer.Box()
		s["b"]["a"] = GafferTest.AddNode()

		s["b"]["i"] = Gaffer.BoxIn()
		s["b"]["i"]["name"].setValue( "in" )
		s["b"]["i"].setup( s["b"]["a"]["op1"] )
		s["b"]["a"]["op1"].setInput( s["b"]["i"]["out"] )

		s["b"]["o"] = Gaffer.BoxOut()
		s["b"]["o"]["name"].setValue( "out" )
		s["b"]["o"].setup( s["b"]["a"]["sum"] )
		s["b"]["o"]["in"].setInput( s["b"]["a"]["sum"] )

		referenceFileName = self.temporaryDirectory() / "test.grf"
		s["b"].exportReference( referenceFileName )

		s["a1"] = GafferTest.AddNode()

		s["r"] = Gaffer.Box()
		s["r"].loadReference( referenceFileName )
		s["r"]["in"].setInput( s["a1"]["sum"] )

		s["a2"] = GafferTest.AddNode()
		s["a2"]["op1"].setInput( s["r"]["out"] )

		def assertReferenceConnections() :

			self.assertTrue( s["a2"]["op1"].source().isSame( s["r"]["a"]["sum"] ) )
			self.assertTrue( s["r"]["a"]["op1"].source().isSame( s["a1"]["sum"] ) )

			self.assertEqual(
				set( s["r"].keys() ),
				set( [ "in", "out", "user", "a", "i", "o" ] ),
			)

		assertReferenceConnections()

		s["r"].loadReference( referenceFileName )

		assertReferenceConnections()

	def testSearchPaths( self ) :

		s = Gaffer.ScriptNode()

		referenceFile = pathlib.Path( "test.grf" )

		boxA = Gaffer.Box( "BoxA" )
		boxA["p"] = Gaffer.StringPlug( defaultValue = "a" )
		s.addChild( boxA )
		boxPathA = self.temporaryDirectory() / "a"
		os.makedirs( boxPathA )
		fileA = boxPathA / referenceFile
		boxA.exportReference( fileA )

		boxB = Gaffer.Box( "BoxB" )
		boxB["p"] = Gaffer.StringPlug( defaultValue = "b" )
		s.addChild( boxB )
		boxPathB = self.temporaryDirectory() / "b"
		os.makedirs( boxPathB )
		fileB = boxPathB / referenceFile
		boxB.exportReference( fileB )

		searchPathA = os.pathsep.join( [boxPathA.as_posix(), boxPathB.as_posix()] )
		searchPathB = os.pathsep.join( [boxPathB.as_posix(), boxPathA.as_posix()] )

		os.environ["GAFFER_REFERENCE_PATHS"] = searchPathA
		s["r"] = Gaffer.Box()

		s["r"].loadReference(referenceFile)
		self.assertEqual( s["r"].referenceFileName(), referenceFile )
		self.assertEqual( s["r"]["p"].getValue(), "a" )

		os.environ["GAFFER_REFERENCE_PATHS"] = searchPathB
		s["r"].loadReference( referenceFile )
		self.assertEqual( s["r"].referenceFileName(), referenceFile )
		self.assertEqual( s["r"]["p"].getValue(), "b" )

	def testLoadThrowsOnMissingFile( self ) :

		s = Gaffer.ScriptNode()
		s["r"] = Gaffer.Box()

		with self.assertRaisesRegex( Exception, "Could not find file 'thisFileDoesntExist.grf'" ) :
			s["r"].loadReference( "thisFileDoesntExist.grf" )

	def testHasMetadataEdit( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p1"] = Gaffer.IntPlug()
		s["b"]["p2"] = Gaffer.IntPlug()

		Gaffer.Metadata.registerValue( s["b"]["p1"], "referenced", "original" )
		Gaffer.Metadata.registerValue( s["b"]["p2"], "referenced", "original" )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "original" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "original" )

		with Gaffer.UndoScope( s ) :
			Gaffer.Metadata.registerValue( s["r"]["p1"], "referenced", "override" )

		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "override" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "original" )

		with Gaffer.UndoScope( s ) :
			Gaffer.Metadata.registerValue( s["r"]["p1"], "referenced", "foo" )
			Gaffer.Metadata.registerValue( s["r"]["p2"], "referenced", "bar" )

		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "foo" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "bar" )

		s.undo()

		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "override" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "original" )

		s.undo()

		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced"), "original" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced"), "original" )

		s.redo()

		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "override" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "original" )

		s.redo()

		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p1"], "referenced" ) )
		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p2"], "referenced" ) )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p1"], "referenced" ), "foo" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p2"], "referenced" ), "bar" )

	def testHasMetadataEditAfterReload( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.IntPlug( defaultValue = 1 )
		Gaffer.Metadata.registerValue( s["b"]["p"], "referenced", "original" )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p"], "referenced" ) )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "referenced" ), "original" )

		Gaffer.Metadata.registerValue( s["r"]["p"], "referenced", "override" )
		p = s["r"]["p"]
		self.assertTrue( s["r"].hasMetadataEdit( p, "referenced" ) )
		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p"], "referenced" ) )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "referenced" ), "override" )

		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# The old plug doesn't have an edit any more, because
		# it doesn't even belong to the reference any more.
		self.assertFalse( s["r"].isAncestorOf( p ) )
		self.assertFalse( s["r"].hasMetadataEdit( p, "referenced" ) )

		# But the new plug does have one.
		self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p"], "referenced" ) )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "referenced"), "override" )

	def testPlugMetadataOverrides( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.IntPlug( defaultValue = 1 )
		Gaffer.Metadata.registerValue( s["b"]["p"], "preset:Red", 0 )
		Gaffer.Metadata.registerValue( s["b"]["p"], "preset:Green", 1 )
		Gaffer.Metadata.registerValue( s["b"]["p"], "preset:Blue", 2 )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		# Make sure the metadata exported on the plug was loaded by the Reference
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Red" ), 0 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Green" ), 1 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Blue" ), 2 )

		# Overriding one of the existing entries
		Gaffer.Metadata.registerValue( s["r"]["p"], "preset:Green", 100 )
		# Add an entirely new metadata entry
		Gaffer.Metadata.registerValue( s["r"]["p"], "preset:Alpha", 3 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Alpha" ), 3 )

		# Change exported metadata and reload.
		# When reloading, the existing data on the Reference is preserved.
		# When creating new Reference, the data on the new instance is as per the referenced box.
		Gaffer.Metadata.registerValue( s["b"]["p"], "preset:Blue", 42 )

		s["b"].exportReference( self.temporaryDirectory() / "test2.grf" )
		s["r"].loadReference( self.temporaryDirectory() / "test2.grf" )

		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Red" ), 0 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Green" ), 100 )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Blue" ), 42 )  # Reverted to referenced value
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"], "preset:Alpha" ), 3 )

		def assertMetadata( script ) :

			# Red hasn't been touched at all, expect value from the referenced box.
			self.assertEqual( Gaffer.Metadata.value( script["r"]["p"], "preset:Red" ), 0 )
			self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p"], "preset:Red" ) )

			# Green has been overridden on the Reference node which needs to be preserved.
			self.assertEqual( Gaffer.Metadata.value( script["r"]["p"], "preset:Green" ), 100 )
			self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p"], "preset:Green" ) )

			# Blue has been changed in the referenced box and the new value needs
			# to come through as the old one hasn't been overridden.
			self.assertEqual( Gaffer.Metadata.value( script["r"]["p"], "preset:Blue" ), 42 )
			self.assertFalse( s["r"].hasMetadataEdit( s["r"]["p"], "preset:Blue" ) )

			# Alpha has been added, which needs to be preserved.
			self.assertEqual( Gaffer.Metadata.value( script["r"]["p"], "preset:Alpha" ), 3 )
			self.assertTrue( s["r"].hasMetadataEdit( s["r"]["p"], "preset:Alpha" ) )

		assertMetadata( s )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		assertMetadata( s2 )

		# Make sure serialising several times doesn't change the serialised
		# data. This could happen if serialised edits wouldn't lead to recorded
		# edits on the new reference.

		s3 = Gaffer.ScriptNode()
		s3.execute( s2.serialise() )

		assertMetadata( s3 )

	def testChildPlugMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()
		s["b"]["p"] = Gaffer.Color3fPlug( defaultValue = imath.Color3f( 0 ) )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["r"] = Gaffer.Box()
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		Gaffer.Metadata.registerValue( s["r"]["p"]["r"], "isRed", True )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		# The metadata needs to be serialised.
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["p"]["r"], "isRed" ), True )

		# It also needs to be transferred on reload
		s["r"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertEqual( Gaffer.Metadata.value( s["r"]["p"]["r"], "isRed" ), True )

	def testUserPlugMetadataSerialisation( self ) :

		s = Gaffer.ScriptNode()

		s["r"] = Gaffer.Box()
		Gaffer.Metadata.registerValue( s["r"]["user"], "hasChild", True )

		s["r"]["user"]["child"] = Gaffer.IntPlug( defaultValue = 1, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		Gaffer.Metadata.registerValue( s["r"]["user"]["child"], "hasChild", False )

		# We don't register edits on user plugs.
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["user"], "hasChild" ) )
		self.assertFalse( s["r"].hasMetadataEdit( s["r"]["user"]["child"], "hasChild" ) )

		s2 = Gaffer.ScriptNode()
		s2.execute( s.serialise() )

		# We do, however, expect changes to be serialised.
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"], "hasChild" ), True )
		self.assertEqual( Gaffer.Metadata.value( s2["r"]["user"]["child"], "hasChild" ), False )

	def testPlugPromotionPreservesMetadata( self ) :

		s = Gaffer.ScriptNode()
		s["b"] = Gaffer.Box()

		s["b"]["p"] = Gaffer.Color3fPlug( defaultValue = imath.Color3f( 0 ) )
		Gaffer.Metadata.registerValue( s["b"]["p"], "isColor", True )

		s["b"].exportReference( self.temporaryDirectory() / "test.grf" )

		s["b2"] = Gaffer.Box()

		s["b2"]["r"] = Gaffer.Box()
		s["b2"]["r"].loadReference( self.temporaryDirectory() / "test.grf" )

		Gaffer.PlugAlgo.promote( s["b2"]["r"]["p"] )

		self.assertEqual( Gaffer.Metadata.value( s["b2"]["p"], "isColor" ), True )

	def testPromotedSpreadsheetDefaultValues( self ) :

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.StringPlug( "string" ) )
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.IntPlug( "int" ) )
		script["box"]["spreadsheet"]["rows"].addRows( 2 )

		script["box"]["spreadsheet"]["rows"][0]["cells"]["string"]["value"].setValue( "default" )
		script["box"]["spreadsheet"]["rows"][0]["cells"]["int"]["value"].setValue( -1 )
		script["box"]["spreadsheet"]["rows"][1]["cells"]["string"]["value"].setValue( "one" )
		script["box"]["spreadsheet"]["rows"][1]["cells"]["int"]["value"].setValue( 1 )
		script["box"]["spreadsheet"]["rows"][2]["cells"]["string"]["value"].setValue( "two" )
		script["box"]["spreadsheet"]["rows"][2]["cells"]["int"]["value"].setValue( 2 )

		script["box"]["spreadsheet"]["rows"][1]["name"].setValue( "row1" )
		script["box"]["spreadsheet"]["rows"][1]["enabled"].setValue( False )

		Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )
		script["box"]["rows"].resetDefault()

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertEqual( len( script["reference"]["rows"] ), len( script["box"]["rows"] ) )
		self.assertEqual( script["reference"]["rows"][0].keys(), script["box"]["rows"][0].keys() )

		for row in range( 0, len( script["box"]["rows"] ) ) :

			self.assertEqual(
				script["reference"]["rows"][row]["name"].defaultValue(),
				script["box"]["rows"][row]["name"].defaultValue()
			)
			self.assertEqual(
				script["reference"]["rows"][row]["enabled"].defaultValue(),
				script["box"]["rows"][row]["enabled"].defaultValue()
			)

			for column in range( 0, len( script["box"]["rows"][0]["cells"].keys() ) ) :

				self.assertEqual(
					script["reference"]["rows"][row]["cells"][column]["value"].defaultValue(),
					script["box"]["rows"][row]["cells"][column]["value"].defaultValue(),
				)
				self.assertEqual(
					script["reference"]["rows"][row]["cells"][column]["enabled"].defaultValue(),
					script["box"]["rows"][row]["cells"][column]["enabled"].defaultValue(),
				)

		self.assertTrue( script["reference"]["rows"].isSetToDefault() )

	def testPromotedSpreadsheetCopyPaste( self ) :

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.StringPlug( "string" ) )
		script["box"]["spreadsheet"]["rows"].addRow()
		Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )
		script["reference"]["rows"][1]["cells"]["string"]["value"].setValue( "test" )

		script.execute( script.serialise( filter = Gaffer.StandardSet( [ script["reference"] ] ) ) )

		self.assertEqual( script["reference1"]["rows"].keys(), script["box"]["rows"].keys() )
		self.assertEqual( script["reference1"]["rows"][1]["cells"].keys(), script["box"]["rows"][1]["cells"].keys() )
		self.assertEqual( script["reference1"]["rows"][1]["cells"]["string"]["value"].getValue(), "test" )

	def testTransformPlugs( self ) :

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		script["box"]["t2"] = Gaffer.Transform2DPlug( defaultTranslate = imath.V2f( 10, 11 ) )
		script["box"]["t2"]["rotate"].setValue( 10 )
		script["box"]["t3"] = Gaffer.TransformPlug( defaultTranslate = imath.V3f( 10, 11, 12 ) )
		script["box"]["t3"]["rotate"].setValue( imath.V3f( 1, 2, 3 ) )

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( script["reference"]["t2"].isSetToDefault() )
		for name in script["reference"]["t2"].keys() :
			self.assertEqual( script["reference"]["t2"][name].defaultValue(), script["box"]["t2"][name].defaultValue() )

		self.assertTrue( script["reference"]["t3"].isSetToDefault() )
		for name in script["reference"]["t3"].keys() :
			self.assertEqual( script["reference"]["t3"][name].defaultValue(), script["box"]["t3"][name].defaultValue() )

	def testCompoundDataPlugs( self ) :

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		script["box"]["p"] = Gaffer.CompoundDataPlug()
		script["box"]["p"]["m"] = Gaffer.NameValuePlug( "a", 10, defaultEnabled = True, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		self.assertEqual( script["box"]["p"]["m"]["name"].defaultValue(), "a" )
		self.assertEqual( script["box"]["p"]["m"]["value"].defaultValue(), 10 )
		self.assertEqual( script["box"]["p"]["m"]["enabled"].defaultValue(), True )
		script["box"]["p"]["m"]["name"].setValue( "b" )
		script["box"]["p"]["m"]["value"].setValue( 11 )
		script["box"]["p"]["m"]["enabled"].setValue( False )

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( script["reference"]["p"].isSetToDefault() )
		self.assertEqual( script["reference"]["p"].defaultHash(), script["box"]["p"].defaultHash() )

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		self.assertEqual( script2["reference"]["p"].keys(), script["box"]["p"].keys() )

	def testPromotedSpreadsheetDuplicateAsBox( self ) :

		script = Gaffer.ScriptNode()

		# Promote Spreadsheet to Box and export for referencing.

		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addRow()
		script["box"]["spreadsheet"]["rows"][1]["name"].setValue( "test" )
		Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )
		script["box"]["rows"].resetDefault()

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		# Reference and then duplicate as box. This is using the same
		# method as used by the "Duplicate as Box" menu in the UI.

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )

		script["duplicate"] = Gaffer.Box()
		script.executeFile( script["reference"].referenceFileName(), parent = script["duplicate"] )
		self.assertEqual( script["duplicate"]["rows"][1]["name"].defaultValue(), "test" )
		self.assertEqual( script["duplicate"]["rows"][1]["name"].getValue(), "test" )

		# Now copy/paste the duplicated box. The row should have retained its name.

		script.execute( script.serialise( filter = Gaffer.StandardSet( [ script["duplicate"] ] ) ) )
		self.assertEqual( script["duplicate1"]["rows"][1]["name"].defaultValue(), "test" )
		self.assertEqual( script["duplicate1"]["rows"][1]["name"].getValue(), "test" )

	def testSpreadsheetWithMixedDefaultAndValueEdits( self ) :

		script = Gaffer.ScriptNode()

		# Make box and promoted spreadsheet

		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.V3iPlug( "c1", defaultValue = imath.V3i( 1, 2, 3 ) ) )
		script["box"]["spreadsheet"]["rows"].addRow()
		promoted = Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )

		# Mess with cell values and defaults

		promoted[1]["cells"]["c1"]["value"]["x"].setValue( 2 ) # Non-default value. Should be ignored on export.
		promoted[1]["cells"]["c1"]["value"]["y"].setValue( 3 )
		promoted[1]["cells"]["c1"]["value"]["y"].resetDefault() # Modified default. Should be preserved on export.
		promoted[1]["cells"]["c1"]["value"]["z"].setValue( 4 )
		promoted[1]["cells"]["c1"]["value"]["z"].resetDefault() # Modified default. Should be preserved on export.

		script["box"].exportReference( self.temporaryDirectory() / "test.grf" )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( self.temporaryDirectory() / "test.grf" )

		self.assertTrue( script["reference"]["rows"].isSetToDefault() )
		self.assertEqual( script["reference"]["rows"][1]["cells"]["c1"]["value"]["x"].getValue(), 1 )
		self.assertEqual( script["reference"]["rows"][1]["cells"]["c1"]["value"]["y"].getValue(), 3 )
		self.assertEqual( script["reference"]["rows"][1]["cells"]["c1"]["value"]["z"].getValue(), 4 )

	def testRampPlug( self ) :

		ramps = [
			IECore.Rampff(
				(
					( 0, 0 ),
					( 0.2, 0.3 ),
					( 0.4, 0.9 ),
					( 1, 1 ),
				),
				IECore.RampInterpolation.CatmullRom
			),
			IECore.Rampff(
				(
					( 1, 1 ),
					( 1, 1 ),
					( 0.2, 0.3 ),
					( 0.4, 0.9 ),
					( 0, 0 ),
					( 0, 0 ),
				),
				IECore.RampInterpolation.Linear
			)
		]

		fileName = self.temporaryDirectory() / "test.grf"

		for nonDefaultAtExport in ( False, True ) :

			for i in range( 0, 2 ) :

				# On one iteration `defaultValue` has more points,
				# and on the other iteration `otherValue` has more
				# points. This is useful for catching bugs because
				# RampPlugs must add plugs to represent points.
				defaultValue = ramps[i]
				otherValue = ramps[(i+1)%2]

				script = Gaffer.ScriptNode()

				# Create Box with RampPlug

				script["box"] = Gaffer.Box()
				script["box"]["ramp"] = Gaffer.RampffPlug( defaultValue = defaultValue )
				if nonDefaultAtExport :
					script["box"]["ramp"].setValue( otherValue )
				script["box"].exportReference( fileName )

				# Reference it and check we get what we want

				script["reference"] = Gaffer.Box()
				script["reference"].loadReference( fileName )

				self.assertEqual( script["reference"]["ramp"].getValue(), defaultValue )
				self.assertEqual( script["reference"]["ramp"].defaultValue(), defaultValue )
				self.assertTrue( script["reference"]["ramp"].isSetToDefault() )

				# Set value on reference and save and reload the script, checking that
				# the newly opened script also has the edited value.

				script["reference"]["ramp"].setValue( otherValue )
				self.assertEqual( script["reference"]["ramp"].getValue(), otherValue )

				script2 = Gaffer.ScriptNode()
				script2.execute( script.serialise() )

				self.assertEqual( script2["reference"]["ramp"].getValue(), otherValue )
				self.assertEqual( script2["reference"]["ramp"].defaultValue(), defaultValue )
				self.assertFalse( script2["reference"]["ramp"].isSetToDefault() )

				# Reload the reference, and check we kept the edited value.

				script["reference"].loadReference( fileName )
				self.assertEqual( script["reference"]["ramp"].getValue(), otherValue )

				# Change default value on box and re-export.

				script["box"]["ramp"].setValue( otherValue )
				script["box"]["ramp"].resetDefault()
				script["box"].exportReference( fileName )

				# If the reference doesn't have an edit to the value,
				# then it should pick up the new value on a reload.

				script["reference"]["ramp"].setToDefault()
				self.assertEqual( script["reference"]["ramp"].getValue(), defaultValue )

				script["reference"].loadReference( fileName )
				self.assertEqual( script["reference"]["ramp"].getValue(), otherValue )
				self.assertEqual( script["reference"]["ramp"].defaultValue(), otherValue )
				self.assertTrue( script["reference"]["ramp"].isSetToDefault() )

	def testRampPlugUpgradeDefault( self ) :

		script = Gaffer.ScriptNode()

		defaultOne = IECore.Rampff(
			(
				( 0, 0 ),
				( 0.2, 0.3 ),
				( 0.4, 0.9 ),
				( 1, 1 ),
			),
			IECore.RampInterpolation.CatmullRom
		)

		defaultTwo = IECore.Rampff(
			(
				( 1, 1 ),
				( 1, 1 ),
				( 0.2, 0.3 ),
				( 0.4, 0.9 ),
				( 0, 0 ),
				( 0, 0 ),
			),
			IECore.RampInterpolation.Linear
		)

		fileName = self.temporaryDirectory() / "test.grf"
		script = Gaffer.ScriptNode()

		# Export a box with a ramp on it

		script["box"] = Gaffer.Box()
		script["box"]["ramp"] = Gaffer.RampffPlug( defaultValue = defaultOne )
		script["box"].exportReference( fileName )

		# Make reference1 at default ramp value, reference2 with modified ramp value

		script["reference1"] = Gaffer.Box()
		script["reference1"].loadReference( fileName )
		self.assertEqual( script["reference1"]["ramp"].defaultValue(), script["box"]["ramp"].defaultValue() )
		self.assertTrue( script["reference1"]["ramp"].isSetToDefault() )

		script["reference2"] = Gaffer.Box()
		script["reference2"].loadReference( fileName )
		self.assertEqual( script["reference2"]["ramp"].defaultValue(), script["box"]["ramp"].defaultValue() )
		self.assertTrue( script["reference2"]["ramp"].isSetToDefault() )
		script["reference2"]["ramp"].pointPlug( 0 )["y"].setValue( 100 )
		self.assertFalse( script["reference2"]["ramp"].isSetToDefault() )
		reference2Value = script["reference2"]["ramp"].getValue()

		# Export a new version with a different default. This should
		# be inherited by reference1 and overridden by reference2.

		script["box"]["ramp"].setValue( defaultTwo )
		script["box"]["ramp"].resetDefault()
		script["box"].exportReference( fileName )

		script["reference1"].loadReference( fileName )
		self.assertEqual( script["reference1"]["ramp"].defaultValue(), script["box"]["ramp"].defaultValue() )
		self.assertTrue( script["reference1"]["ramp"].isSetToDefault() )

		script["reference2"].loadReference( fileName )
		self.assertEqual( script["reference2"]["ramp"].defaultValue(), script["box"]["ramp"].defaultValue() )
		self.assertFalse( script["reference2"]["ramp"].isSetToDefault() )
		self.assertEqual( script["reference2"]["ramp"].getValue(), reference2Value )

	def testAddingChildPlugs( self ) :

		# Export a box with a CompoundDataPlug and RowsPlug,
		# both without additional members/rows.

		script = Gaffer.ScriptNode()

		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.IntPlug( "c1" ) )
		Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )

		script["box"]["node"] = Gaffer.Node()
		script["box"]["node"]["user"]["compoundData"] = Gaffer.CompoundDataPlug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		Gaffer.PlugAlgo.promoteWithName( script["box"]["node"]["user"]["compoundData"], "compoundData" )

		# also test promotion not directly to the box, but to a plug inside the box

		script["box"]["container"] = Gaffer.Plug( flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["spreadsheetInPlug"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheetInPlug"]["rows"].addColumn( Gaffer.IntPlug( "c1" ) )
		Gaffer.PlugAlgo.promote( script["box"]["spreadsheetInPlug"]["rows"], parent = script["box"]["container"] )

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		# Load it onto a Reference, and add some members/rows.

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( fileName )

		script["reference"]["rows"].addRows( 2 )
		for i, row in enumerate( script["reference"]["rows"] ) :
			row["cells"]["c1"]["value"].setValue( i )

		script["reference"]["compoundData"]["m1"] = Gaffer.NameValuePlug( "test1", 10 )
		script["reference"]["compoundData"]["m2"] = Gaffer.NameValuePlug( "test2", 20 )

		script["reference"]["container"]["rows"].addRows( 2 )
		for i, row in enumerate( script["reference"]["container"]["rows"] ) :
			row["cells"]["c1"]["value"].setValue( i )

		def assertExpectedChildren( reference ) :

			self.assertEqual( len( reference["rows"] ), 3 )
			for i, row in enumerate( reference["rows"] ) :
				self.assertEqual( row["cells"]["c1"]["value"].getValue(), i )
				self.assertEqual( reference.isChildEdit( row ), i > 0 )

			self.assertEqual( len( reference["spreadsheet"]["rows"] ), 3 )
			self.assertEqual( reference["spreadsheet"]["rows"].getInput(), reference["rows"] )

			self.assertEqual( len( reference["compoundData"] ), 2 )
			self.assertEqual( reference["compoundData"]["m1"]["name"].getValue(), "test1" )
			self.assertEqual( reference["compoundData"]["m1"]["value"].getValue(), 10 )
			self.assertEqual( reference["compoundData"]["m2"]["name"].getValue(), "test2" )
			self.assertEqual( reference["compoundData"]["m2"]["value"].getValue(), 20 )
			self.assertTrue( reference.isChildEdit( reference["compoundData"]["m1"] ) )
			self.assertTrue( reference.isChildEdit( reference["compoundData"]["m2"] ) )

			self.assertEqual( len( reference["node"]["user"]["compoundData"] ), 2 )
			self.assertEqual( reference["node"]["user"]["compoundData"].getInput(), reference["compoundData"] )

			self.assertFalse( reference.isChildEdit( reference["rows"] ) )
			self.assertFalse( reference.isChildEdit( reference["compoundData"] ) )
			self.assertFalse( reference.isChildEdit( reference["compoundData"]["m1"]["value"] ) )

			self.assertEqual( len( reference["container"]["rows"] ), 3 )
			for i, row in enumerate( reference["container"]["rows"] ) :
				self.assertEqual( row["cells"]["c1"]["value"].getValue(), i )
				self.assertEqual( reference.isChildEdit( row ), i > 0 )

			self.assertEqual( len( reference["spreadsheetInPlug"]["rows"] ), 3 )
			self.assertEqual( reference["spreadsheetInPlug"]["rows"].getInput(), reference["container"]["rows"] )

		assertExpectedChildren( script["reference"] )

		# Reload the reference, and check that our edits have been kept.

		script["reference"].loadReference( fileName )
		assertExpectedChildren( script["reference"] )

		# Do it again, to be sure edit tracking has been maintained
		# across reload.

		script["reference"].loadReference( fileName )
		assertExpectedChildren( script["reference"] )

		# Save and reload the script, and check our edits have been kept.

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		assertExpectedChildren( script2["reference"] )

	def testAddAndRemoveSpreadsheetColumns( self ) :

		script = Gaffer.ScriptNode()

		script["box"] = Gaffer.Box()

		script["box"]["spreadsheet"] = Gaffer.Spreadsheet()
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.IntPlug( "c1" ) )
		script["box"]["spreadsheet"]["rows"].addColumn( Gaffer.FloatPlug( "c2" ) )
		Gaffer.PlugAlgo.promote( script["box"]["spreadsheet"]["rows"] )

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( fileName )

		script["reference"]["rows"].addRows( 3 )

		for i, row in enumerate( script["reference"]["rows"] ) :
			row["cells"]["c1"]["value"].setValue( i )
			row["cells"]["c2"]["value"].setValue( i + 1 )

		def assertCellValues( referencedRows, removedColumns = {} ) :

			for i, row in enumerate( script["reference"]["rows"] ) :
				if "c1" not in removedColumns :
					self.assertEqual( row["cells"]["c1"]["value"].getValue(), i )
				if "c2" not in removedColumns :
					self.assertEqual( row["cells"]["c2"]["value"].getValue(), i + 1 )

		def assertColumnsMatch( referencedRows, expectedRow ) :

			for row in referencedRows :
				self.assertEqual( len( row["cells"] ), len( expectedRow["cells"] ) )
				for i, cell in enumerate( row["cells"] ) :
					self.assertEqual( cell.getName(), expectedRow["cells"][i].getName() )
					self.assertEqual( repr( cell["value"] ), repr( expectedRow["cells"][i]["value"] ) )

		assertCellValues( script["reference"]["rows"] )
		assertColumnsMatch( script["reference"]["rows"], script["box"]["rows"].defaultRow() )

		script["box"]["rows"].addColumn( Gaffer.StringPlug( "c3" ) )
		script["box"]["rows"].addColumn( Gaffer.BoolPlug( "c4" ) )
		script["box"]["rows"].removeColumn( 1 ) # Remove "c2"
		script["box"].exportReference( fileName )

		script["reference"].loadReference( fileName )
		self.assertTrue( script["reference"].isReference() )
		self.assertEqual( script["reference"].referenceFileName(), fileName )
		assertCellValues( script["reference"]["rows"], removedColumns = { "c2" } )
		assertColumnsMatch( script["reference"]["rows"], script["box"]["rows"].defaultRow() )

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		assertColumnsMatch( script2["reference"]["rows"], script["box"]["rows"].defaultRow() )

	def testChildNodesAreReadOnlyMetadata( self ) :

		s = Gaffer.ScriptNode()

		s["n1"] = GafferTest.AddNode()

		b = Gaffer.Box.create( s, Gaffer.StandardSet( [ s["n1"] ] ) )
		self.assertFalse( Gaffer.MetadataAlgo.getChildNodesAreReadOnly( b ) )

		b.exportReference( self.temporaryDirectory() / "test.grf" )

		s["r1"] = Gaffer.Box()
		self.assertFalse( Gaffer.MetadataAlgo.getChildNodesAreReadOnly( s["r1"] ) )
		s["r1"].loadReference( self.temporaryDirectory() / "test.grf" )
		self.assertTrue( Gaffer.MetadataAlgo.getChildNodesAreReadOnly( s["r1"] ) )

		# bake in the metadata into the Box to test if it will be handled by the Reference
		Gaffer.MetadataAlgo.setChildNodesAreReadOnly( b, False )

		b.exportReference( self.temporaryDirectory() / "testWithMetadata.grf" )

		s["r2"] = Gaffer.Box()
		s["r2"].loadReference( self.temporaryDirectory() / "testWithMetadata.grf" )

		self.assertTrue( Gaffer.MetadataAlgo.getChildNodesAreReadOnly( s["r2"] ) )

	def testInternalConnectionsNotSerialised( self ) :

		script = Gaffer.ScriptNode()

		script["box"] = Gaffer.Box()
		# Testing both `In` and `Out` plugs, because although logically
		# outputs should have `direction == Out`, in practice the UI only
		# lets folks make input plugs, so that's what they use.
		script["box"]["p1"] = Gaffer.IntPlug()
		script["box"]["p2"] = Gaffer.IntPlug( direction = Gaffer.Plug.Direction.Out )
		script["box"]["__add1"] = GafferTest.AddNode()
		script["box"]["__add2"] = GafferTest.AddNode()
		script["box"]["p1"].setInput( script["box"]["__add1"]["sum"] )
		script["box"]["p2"].setInput( script["box"]["__add2"]["sum"] )

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( fileName )

		self.assertEqual( script["reference"]["p1"].getInput(), script["reference"]["__add1"]["sum"] )
		self.assertEqual( script["reference"]["p2"].getInput(), script["reference"]["__add2"]["sum"] )

		serialisation = script.serialise( filter = Gaffer.StandardSet( [ script["reference" ] ] ) )
		self.assertNotIn( "setInput", serialisation )

		script2 = Gaffer.ScriptNode()
		script2.execute( serialisation )

		self.assertEqual( script2["reference"]["p1"].getInput(), script2["reference"]["__add1"]["sum"] )
		self.assertEqual( script2["reference"]["p2"].getInput(), script2["reference"]["__add2"]["sum"] )

	def testChangeInternalConnection( self ) :

		# Publish reference with internal connection to output plug, and check
		# that it can be loaded by a Reference node.

		script = Gaffer.ScriptNode()

		script["box"] = Gaffer.Box()
		script["box"]["p"] = Gaffer.IntPlug( direction = Gaffer.Plug.Direction.Out )
		script["box"]["__add1"] = GafferTest.AddNode()
		script["box"]["__add2"] = GafferTest.AddNode()
		script["box"]["p"].setInput( script["box"]["__add1"]["sum"] )

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( fileName )
		self.assertEqual( script["reference"]["p"].getInput(), script["reference"]["__add1"]["sum"] )

		# Republish the reference with a different internal connection.

		script["box"]["p"].setInput( script["box"]["__add2"]["sum"] )
		script["box"].exportReference( fileName )

		import shutil
		shutil.copy( fileName, "/tmp/test.gfr" )

		# Check that if we serialise and reload the Reference node, we
		# pick up the new internal connection.

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		self.assertEqual( script2["reference"]["p"].getInput(), script2["reference"]["__add2"]["sum"] )

	def testExternalSiblingConnectionsPreserved( self ) :

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()
		script["box"]["p1"] = Gaffer.IntPlug()
		script["box"]["p2"] = Gaffer.IntPlug()

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		script["reference"] = Gaffer.Box()
		script["reference"].loadReference( fileName )
		script["reference"]["p2"].setInput( script["reference"]["p1"] )

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		self.assertEqual( script2["reference"]["p2"].getInput(), script2["reference"]["p1"] )

	def testLoadReferenceOnBoxWithLocalBoxIn( self ) :

		# Make an empty `.grf` file.

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		# Edit the box to add a BoxIn node.

		script["box"]["boxIn"] = Gaffer.BoxIn()
		script["box"]["boxIn"]["name"].setValue( "in" )
		script["box"]["boxIn"].setup( Gaffer.IntPlug() )

		# Load the reference. The existing contents of the
		# box should have been cleared.

		script["box"].loadReference( fileName )
		self.assertEqual( script["box"].referenceFileName(), fileName )
		self.assertEqual( script["box"].keys(), [ "user"] )

	def __assertGraphsMatch( self, root1, root2 ) :

		def walk( graphComponent1, graphComponent2 ) :

			if graphComponent1.getName() == "unsavedChanges" and isinstance( graphComponent1.parent(), Gaffer.ScriptNode ) :
				# Ignore `ScriptNode.unsavedChanges`
				return

			message = "(At {})".format( graphComponent1.relativeName( root1.parent() ) )

			self.assertIs( type( graphComponent1 ), type( graphComponent2 ), message )

			if isinstance( graphComponent1, Gaffer.SubGraph ) :

				self.assertEqual( graphComponent1.referenceFileName(), graphComponent2.referenceFileName(), message )

			elif isinstance( graphComponent1, Gaffer.Plug ) :

				self.assertEqual( graphComponent1.getFlags(), graphComponent2.getFlags(), message )
				input1 = graphComponent1.getInput()
				input2 = graphComponent2.getInput()
				if input1 is not None :
					self.assertIsNotNone( input2, message )
					self.assertEqual( input1.relativeName( root1 ), input2.relativeName( root2 ), message )
				else :
					self.assertIsNone( input2, message )

				if hasattr( graphComponent1, "getValue" ) :
					self.assertEqual( graphComponent1.getValue(), graphComponent2.getValue(), message )
				if hasattr( graphComponent1, "minValue" ) :
					self.assertEqual( graphComponent1.minValue(), graphComponent2.minValue(), message )
				if hasattr( graphComponent1, "maxValue" ) :
					self.assertEqual( graphComponent1.maxValue(), graphComponent2.maxValue(), message )
				if hasattr( graphComponent1, "defaultValue" ) :
					self.assertEqual( graphComponent1.defaultValue(), graphComponent2.defaultValue(), message )

			self.assertEqual( graphComponent1.keys(), graphComponent2.keys(), message )
			for key in graphComponent1.keys() :
				walk( graphComponent1[key], graphComponent2[key] )

		walk( root1, root2 )

	def testUndoLoadReferenceOnBoxWithLocalNodes( self ) :

		# Make an empty `.grf` file.

		script = Gaffer.ScriptNode()
		script["box"] = Gaffer.Box()

		fileName = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( fileName )

		# Make a new script with two boxes, one empty and one
		# with some contents.

		preconditionScript = Gaffer.ScriptNode()

		preconditionScript["box1"] = Gaffer.Box()

		preconditionScript["box2"] = Gaffer.Box()
		preconditionScript["box2"]["add"] = GafferTest.AddNode()
		Gaffer.PlugAlgo.promote( preconditionScript["box2"]["add"]["op1"] )
		Gaffer.PlugAlgo.promote( preconditionScript["box2"]["add"]["sum"] )

		preconditionScript["multiply"] = GafferTest.MultiplyNode()
		preconditionScript["box2"]["op1"].setInput( preconditionScript["multiply"]["product"] )

		# Make a copy of that script to operate on.

		script = Gaffer.ScriptNode()
		script.execute( preconditionScript.serialise() )
		self.__assertGraphsMatch( script, preconditionScript )

		# Load the reference onto both boxes, and check that they're
		# both the same.

		with Gaffer.UndoScope( script ) :
			script["box1"].loadReference( fileName )
			script["box2"].loadReference( fileName )

		self.__assertGraphsMatch( script["box1"], script["box2"] )

		postConditionScript = Gaffer.ScriptNode()
		postConditionScript.execute( script.serialise() )
		self.__assertGraphsMatch( script, postConditionScript )

		# Undo, and we should get back at our original condition.

		script.undo()
		self.__assertGraphsMatch( script, preconditionScript )

		# Redo, and we should get the references back.

		script.redo()
		self.__assertGraphsMatch( script, postConditionScript )

	def testInstanceCreatedSignal( self ) :

		cs = GafferTest.CapturingSlot( Gaffer.Box.instanceCreatedSignal() )

		box = Gaffer.Box()
		reference = Gaffer.Reference()
		derived = self.DerivedBox()

		self.assertEqual(
			[ x[0] for x in cs ],
			[ box, reference, derived ]
		)

	# Legacy subclasses could use the `Dynamic` flag to control
	# serialisation of plugs added in the constructor.

	class LegacySubclass( Gaffer.Box ) :

		def __init__( self, name = "LegacySubclass" ) :

			Gaffer.Box.__init__( self, name )

			self["nonDynamicPlug"] = Gaffer.IntPlug()

	IECore.registerRunTimeTyped( LegacySubclass )

	def testLegacySubclass( self ) :

		# Make a LegacySubclass and add a mix of
		# referenceable and non-referenceable plugs.

		script = Gaffer.ScriptNode()
		script["box"] = self.LegacySubclass()
		script["box"]["nonDynamicPlug"].setValue( 10 )
		script["box"]["plugForReferencing"] = Gaffer.StringPlug( defaultValue = "default", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["nodeForReferencing"] = GafferTest.AddNode()
		script["box"]["nodeForReferencing"]["op1"].setValue( 10 )
		script["box"]["__uiPosition"] = Gaffer.V2fPlug( defaultValue = imath.V2f( 2 ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["user"]["userPlug"] = Gaffer.StringPlug( defaultValue = "default", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["plugForReferencing"].setValue( "nonDefault" )
		script["box"]["user"]["userPlug"].setValue( "nonDefault" )

		# Make sure we can serialise and reload it.

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		self.assertEqual( script2["box"].keys(), script["box"].keys() )
		self.assertEqual( script2["box"]["nonDynamicPlug"].getValue(), 10 )
		self.assertEqual( script2["box"]["plugForReferencing"].getValue(), "nonDefault" )
		self.assertEqual( script2["box"]["nodeForReferencing"]["op1"].getValue(), 10 )
		self.assertEqual( script2["box"]["__uiPosition"].getValue(), imath.V2f( 2 ) )
		self.assertEqual( script2["box"]["user"]["userPlug"].getValue(), "nonDefault" )

		# And export and reference it.

		path = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( path )
		self.assertNotIn( "nonDynamicPlug", path.read_text() )
		self.assertNotIn( "__uiPosition", path.read_text() )
		self.assertNotIn( "userPlug", path.read_text() )

		script["reference"] = self.LegacySubclass()
		script["reference"].loadReference( path )
		self.assertEqual( script["reference"]["nonDynamicPlug"].getValue(), 0 )
		self.assertEqual( script["reference"]["plugForReferencing"].getValue(), "default" )
		self.assertEqual( script["reference"]["nodeForReferencing"]["op1"].getValue(), 10 )
		self.assertNotIn( "__uiPosition", script["reference"] )
		self.assertNotIn( "userPlug", script["reference"]["user"] )

	# New subclasses should control the serialisation/referenceability
	# of plugs and nodes by overriding `_childIsReferenceable()`

	class NewSubclass( Gaffer.Box ) :

		def __init__( self, name = "NewSubclass" ) :

			Gaffer.Box.__init__( self, name )

			self["nonReferenceablePlug"] = Gaffer.IntPlug()
			self["nonReferenceableNode"] = Gaffer.Node()

		def _childIsReferenceable( self, child ) :

			return child not in ( self["nonReferenceablePlug"], self["nonReferenceableNode"] )

	IECore.registerRunTimeTyped( NewSubclass )

	def testNewSubclass( self ) :

		# Make a NewSubclass and add a mix of
		# referenceable and non-referenceable plugs.

		script = Gaffer.ScriptNode()
		script["box"] = self.NewSubclass()
		script["box"]["nonReferenceablePlug"].setValue( 10 )
		script["box"]["plugForReferencing"] = Gaffer.StringPlug( defaultValue = "default" )
		script["box"]["nodeForReferencing"] = GafferTest.AddNode()
		script["box"]["nodeForReferencing"]["op1"].setValue( 10 )
		script["box"]["__uiPosition"] = Gaffer.V2fPlug( defaultValue = imath.V2f( 2 ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["user"]["userPlug"] = Gaffer.StringPlug( defaultValue = "default", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		script["box"]["plugForReferencing"].setValue( "nonDefault" )
		script["box"]["user"]["userPlug"].setValue( "nonDefault" )

		script2 = Gaffer.ScriptNode()
		script2.execute( script.serialise() )
		self.assertEqual( script2["box"].keys(), script["box"].keys() )
		self.assertEqual( script2["box"]["nonReferenceablePlug"].getValue(), 10 )
		self.assertEqual( script2["box"]["plugForReferencing"].getValue(), "nonDefault" )
		self.assertEqual( script2["box"]["nodeForReferencing"]["op1"].getValue(), 10 )
		self.assertEqual( script2["box"]["__uiPosition"].getValue(), imath.V2f( 2 ) )
		self.assertEqual( script2["box"]["user"]["userPlug"].getValue(), "nonDefault" )

		# And export and reference it.

		path = self.temporaryDirectory() / "test.grf"
		script["box"].exportReference( path )
		self.assertNotIn( "nonReferenceablePlug", path.read_text() )
		self.assertNotIn( "nonReferenceableNode", path.read_text() )
		self.assertNotIn( "userPlug", path.read_text() )

		script["reference"] = self.NewSubclass()
		script["reference"].loadReference( path )
		self.assertEqual( script["reference"]["nonReferenceablePlug"].getValue(), 0 )
		self.assertEqual( script["reference"]["plugForReferencing"].getValue(), "default" )
		self.assertEqual( script["reference"]["nodeForReferencing"]["op1"].getValue(), 10 )
		self.assertNotIn( "__uiPosition", script["reference"] )
		self.assertNotIn( "userPlug", script["reference"]["user"] )
