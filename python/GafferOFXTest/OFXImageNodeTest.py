##########################################################################
#
#  Copyright (c) 2026, Lucien Fostier. All rights reserved.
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

import unittest
import os

import imath

import IECore
import Gaffer
import GafferImage
import GafferTest
import GafferOFX

class OFXImageNodeTest( GafferTest.TestCase ) :

	def setUp( self ) :

		GafferTest.TestCase.setUp( self )
		requiredPlugins = (
			"net.sf.openfx.Invert",
			"uk.co.thefoundry.BasicGainPlugin",
			"uk.co.thefoundry.BoxBlurPlugin",
		)
		installed = set( GafferOFX.Host.pluginIDs() )
		missing = [ pluginId for pluginId in requiredPlugins if pluginId not in installed ]
		if missing :
			self.skipTest( "Missing OFX plugins: %s" % ", ".join( missing ) )

	# -----------------------------------------------------------------------
	# Instance lifecycle
	# -----------------------------------------------------------------------

	def testCreatePluginInstance( self ) :

		scriptNode = Gaffer.ScriptNode()
		node = GafferOFX.OFXImageNode()
		scriptNode.addChild( node )

		self.assertFalse( node.createPluginInstance() )
		node["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( node.createPluginInstance() )

	def testPlugSetEagerlyCreates( self ) :

		# Changing `pluginId` recreates the instance eagerly on the main
		# thread. Plugin initialisation, including create-time param writes,
		# and plug setup are only legal outside computes. Lazy creation
		# inside a compute drops initialisation writes and mutates the graph
		# mid-compute.
		s = Gaffer.ScriptNode()
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 64, 64 ) )
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		# Parameters exist immediately, so no render is needed.
		self.assertIn( "scale", n["parameters"] )
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tile ), n["out"].tileSize() * n["out"].tileSize() )

	def testLoadPluginExplicit( self ) :

		# `loadPlugin( pluginId )` is the explicit authoring entry point:
		# descriptor walk + `setupPlugs` + instance creation in one
		# `UndoScope`.
		s = Gaffer.ScriptNode()
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		self.assertEqual( n["pluginId"].getValue(), "uk.co.thefoundry.BasicGainPlugin" )
		self.assertIn( "scale", n["parameters"] )
		self.assertIsInstance( n["parameters"]["scale"], Gaffer.FloatPlug )

		# Render works without an extra `createPluginInstance` call.
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 64, 64 ) )
		n["in"].setInput( cb["out"] )
		n["parameters"]["scale"].setValue( 2.0 )
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertGreater( sum( 1 for v in tile if abs( v ) > 1e-6 ), 0 )

	def testLoadPluginKeepValues( self ) :

		# `keepExistingValues = True` preserves user values and connections
		# for compatible params; `False` resets to defaults.
		s = Gaffer.ScriptNode()
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		n["parameters"]["scale"].setValue( 3.0 )

		# Reload the same plugin keeping values.
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		self.assertAlmostEqual( n["parameters"]["scale"].getValue(), 3.0, places = 5 )

		# Reload resetting to defaults.
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", False ) )
		# `BasicGain` default `scale` is 1.0 (check descriptor default preserved).
		self.assertAlmostEqual( n["parameters"]["scale"].getValue(), 1.0, places = 5 )

	def testStalePlugRecovery( self ) :

		# Corrupt a param plug type. `loadPlugin` must replace it with a
		# warning and render correctly.
		s = Gaffer.ScriptNode()
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		n["parameters"]["scale"].setValue( 2.0 )

		# Corrupt the `scale` plug: replace `FloatPlug` with `IntPlug`.
		bad = Gaffer.IntPlug( "scale", Gaffer.Plug.Direction.In, 0, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		# The structural change triggers `destroyInstance`, as expected.
		n["parameters"].setChild( "scale", bad )
		# The instance is destroyed by the structural change. Reloading must
		# fix the type and reset the value to the default, so the user value
		# is lost.
		with IECore.CapturingMessageHandler() as mh :
			self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		self.assertIsInstance( n["parameters"]["scale"], Gaffer.FloatPlug )
		# Renders without crashing.
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 64, 64 ) )
		n["in"].setInput( cb["out"] )
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tile ), n["out"].tileSize() * n["out"].tileSize() )

	def testStructuralInvalidation( self ) :

		# Deleting a parameter plug destroys the instance; the next use
		# recreates it cleanly.
		s = Gaffer.ScriptNode()
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 64, 64 ) )
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		n["parameters"]["scale"].setValue( 2.0 )
		tile1 = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertGreater( sum( 1 for v in tile1 if abs( v ) > 1e-6 ), 0 )

		# Delete the `scale` plug, a structural change that triggers
		# `destroyInstance`.
		n["parameters"].removeChild( n["parameters"]["scale"] )
		self.assertNotIn( "scale", n["parameters"] )
		# The next use errors cleanly (no dangling-pointer crash): in-compute
		# creation is bind-only, so the missing plug surfaces as a
		# "reload the plugin" warning instead of mutating the graph.
		with IECore.CapturingMessageHandler() as mh :
			tile2 = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertTrue( any( "out of date" in m.message for m in mh.messages ) )
		# Explicit reload on the main thread restores the plug and rendering.
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		self.assertIn( "scale", n["parameters"] )
		tile3 = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tile3 ), n["out"].tileSize() * n["out"].tileSize() )
		self.assertGreater( sum( 1 for v in tile3 if abs( v ) > 1e-6 ), 0 )

	def testEffectInstanceProjectSize( self ) :

		scriptNode = Gaffer.ScriptNode()
		node = GafferOFX.OFXImageNode()
		node["pluginId"].setValue( "net.sf.openfx.Invert" )
		scriptNode.addChild( node )
		node.createPluginInstance()

		with scriptNode.context() :
			self.assertEqual( node.effectInstanceProjectSize(), ( 1920.0, 1080.0 ) )

			defaultFormatPlug = GafferImage.FormatPlug.acquireDefaultFormatPlug( scriptNode )
			f = GafferImage.Format( 100, 200, 2 )
			defaultFormatPlug.setValue( f )

			self.assertEqual( node.effectInstanceProjectSize(), ( 100.0, 200.0 ) )

			for channel in [ "R", "G", "B", "A" ] :
				channelData = node["out"].channelData( channel, imath.V2i( 0 ) )
				self.assertEqual( len( channelData ), node["out"].tileSize() * node["out"].tileSize() )

	def testMaskPlug( self ) :

		# Plugins with a `Mask` clip should expose an `ImagePlug` input.
		n = GafferOFX.OFXImageNode()
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )
		self.assertTrue( "mask" in n )
		self.assertIsInstance( n["mask"], GafferImage.ImagePlug )

		# Plugins without extra clips should not have a `mask` plug.
		n2 = GafferOFX.OFXImageNode()
		n2["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		self.assertTrue( n2.createPluginInstance() )
		self.assertFalse( "mask" in n2 )

	def testPassThrough( self ) :

		# For a filter with default parameters, `format`, `dataWindow` and
		# `channelNames` should have the same values as the input (though
		# hashes differ because the render buffer hash includes all input
		# dependencies).

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		self.assertEqual( cb["out"]["format"].getValue(), n["out"]["format"].getValue() )
		self.assertEqual( cb["out"]["dataWindow"].getValue(), n["out"]["dataWindow"].getValue() )
		self.assertEqual(
			list( cb["out"]["channelNames"].getValue() ),
			list( n["out"]["channelNames"].getValue() )
		)

		# Channel data should not pass through because `Invert` modifies it.
		dw = n["out"]["dataWindow"].getValue()
		self.assertNotEqual(
			GafferImage.Sampler( cb["out"], "R", dw ).sample( 0, 0 ),
			GafferImage.Sampler( n["out"], "R", dw ).sample( 0, 0 ),
		)

	def testCroppedInputKeepsInputFormat( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		crop = GafferImage.Crop()
		s.addChild( crop )
		crop["in"].setInput( cb["out"] )
		crop["areaSource"].setValue( GafferImage.Crop.AreaSource.Area )
		crop["area"].setValue( imath.Box2i( imath.V2i( 64 ), imath.V2i( 192 ) ) )
		crop["affectDataWindow"].setValue( True )
		crop["affectDisplayWindow"].setValue( False )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( crop["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		self.assertEqual( crop["out"]["format"].getValue(), n["out"]["format"].getValue() )
		self.assertEqual( crop["out"]["dataWindow"].getValue(), n["out"]["dataWindow"].getValue() )

	# -----------------------------------------------------------------------
	# Dirty propagation and hashing
	# -----------------------------------------------------------------------

	def testAffects( self ) :

		# Use a connected node to exercise the tiled `affects` path.
		s = Gaffer.ScriptNode()
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		rb = n["__ofxRenderBuffer"]
		tb = n["__ofxTileBuffer"]

		# Wiring is the union of the tiled and full-frame paths (it must
		# not depend on mutable render state): metadata affects the render
		# buffer, channel data drives both buffers.
		self.assertIn( rb, n.affects( n["in"]["format"] ) )
		self.assertIn( rb, n.affects( n["in"]["dataWindow"] ) )
		self.assertIn( rb, n.affects( n["in"]["channelNames"] ) )

		# Input `channelData` drives both buffers.
		self.assertIn( rb, n.affects( n["in"]["channelData"] ) )
		self.assertIn( tb, n.affects( n["in"]["channelData"] ) )

		# Tile buffer drives output `channelData`.
		self.assertIn( n["out"]["channelData"], n.affects( tb ) )

		# Mask clip plugs' `channelData` drives both buffers.
		self.assertIn( rb, n.affects( n["mask"]["channelData"] ) )
		self.assertIn( tb, n.affects( n["mask"]["channelData"] ) )

		# Mask clip metadata affects the render buffer.
		self.assertIn( rb, n.affects( n["mask"]["format"] ) )
		self.assertIn( rb, n.affects( n["mask"]["dataWindow"] ) )
		self.assertIn( rb, n.affects( n["mask"]["channelNames"] ) )

		# Plugin ID and parameters drive both tile buffer and render buffer.
		self.assertIn( tb, n.affects( n["pluginId"] ) )
		self.assertIn( rb, n.affects( n["pluginId"] ) )
		self.assertIn( tb, n.affects( n["parameters"]["mix"] ) )
		self.assertIn( rb, n.affects( n["parameters"]["mix"] ) )

		# Render buffer affects all output image properties.
		self.assertIn( n["out"]["format"], n.affects( rb ) )
		self.assertIn( n["out"]["dataWindow"], n.affects( rb ) )
		self.assertIn( n["out"]["channelNames"], n.affects( rb ) )
		self.assertIn( n["out"]["channelData"], n.affects( rb ) )

	def testHashChangesWithParameter( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		self.assertTrue( n.createPluginInstance() )

		n["parameters"]["scale"].setValue( 1.0 )
		h1 = n["out"].channelDataHash( "R", imath.V2i( 0 ) )

		n["parameters"]["scale"].setValue( 2.0 )
		h2 = n["out"].channelDataHash( "R", imath.V2i( 0 ) )
		self.assertNotEqual( h1, h2 )

	def testMaskHashChangesOnConnection( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		h1 = n["out"].channelDataHash( "R", imath.V2i( 0 ) )

		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 256, 256 ) )
		mask["color"].setValue( imath.Color4f( 0.5, 0.5, 0.5, 1 ) )
		n["mask"].setInput( mask["out"] )

		h2 = n["out"].channelDataHash( "R", imath.V2i( 0 ) )
		self.assertNotEqual( h1, h2 )

	def testMaskHashChangesOnContent( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 256, 256 ) )
		mask["color"].setValue( imath.Color4f( 1, 1, 1, 1 ) )
		n["mask"].setInput( mask["out"] )

		hWhite = n["out"].channelDataHash( "R", imath.V2i( 0 ) )

		mask["color"].setValue( imath.Color4f( 0, 0, 0, 0 ) )
		hBlack = n["out"].channelDataHash( "R", imath.V2i( 0 ) )
		self.assertNotEqual( hWhite, hBlack )

	def testMaskHashWithoutSourceInput( self ) :

		# Same as above but with `in` disconnected: the compute side
		# takes the full-frame path (which reads the mask), so the hash
		# must follow it there instead of the tile path.
		s = Gaffer.ScriptNode()

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 256, 256 ) )
		mask["color"].setValue( imath.Color4f( 1, 1, 1, 1 ) )
		n["mask"].setInput( mask["out"] )

		hWhite = n["out"].channelDataHash( "R", imath.V2i( 0 ) )

		mask["color"].setValue( imath.Color4f( 0, 0, 0, 0 ) )
		hBlack = n["out"].channelDataHash( "R", imath.V2i( 0 ) )
		self.assertNotEqual( hWhite, hBlack )

	def testRGBOnlyInput( self ) :

		scriptNode = Gaffer.ScriptNode()
		c = GafferImage.Checkerboard()
		scriptNode.addChild( c )
		c["format"].setValue( GafferImage.Format( 64, 64 ) )
		c["colorA"].setValue( imath.Color4f( 0.01, 0.47, 0.00, 1.0 ) )
		c["colorB"].setValue( imath.Color4f( 0.50, 0.42, 0.81, 1.0 ) )

		dc = GafferImage.DeleteChannels()
		scriptNode.addChild( dc )
		dc["in"].setInput( c["out"] )
		dc["mode"].setValue( GafferImage.DeleteChannels.Mode.Keep )
		dc["channels"].setValue( "R G B" )
		self.assertEqual( list( dc["out"]["channelNames"].getValue() ), [ "R", "G", "B" ] )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( dc["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		n.createPluginInstance()

		# The `InvertExample` describes RGBA output clips, so the output
		# includes an A channel even though the input is RGB-only.
		channels = list( n["out"]["channelNames"].getValue() )
		self.assertEqual( channels, [ "R", "G", "B", "A" ] )

		# Verify that channels produce distinct non-grey values.
		dw = n["out"]["dataWindow"].getValue()
		r0 = GafferImage.Sampler( n["out"], "R", dw ).sample( 0, 0 )
		g0 = GafferImage.Sampler( n["out"], "G", dw ).sample( 0, 0 )
		b0 = GafferImage.Sampler( n["out"], "B", dw ).sample( 0, 0 )
		self.assertNotAlmostEqual( r0, g0, places = 3 )
		self.assertNotAlmostEqual( g0, b0, places = 3 )

		# The input has no Alpha channel, so `readPlugToRGBA` injects
		# alpha = 1.0 for the OFX buffer. `Invert` computes out = 1.0 - in,
		# so the output alpha should be 0.0 everywhere.
		aSampler = GafferImage.Sampler( n["out"], "A", dw )
		self.assertAlmostEqual( aSampler.sample( 0, 0 ), 0.0, places = 5 )
		for x in [ 10, 32, 50 ] :
			self.assertAlmostEqual( aSampler.sample( x, x ), 0.0, places = 5 )

	def testAlphaOnlyInput( self ) :

		scriptNode = Gaffer.ScriptNode()
		c = GafferImage.Checkerboard()
		scriptNode.addChild( c )
		# Tile-covering format: tile (0, 0) must sit fully inside the data
		# window, since out-of-window pixel values are undefined and differ
		# between the OFX path (zeros) and native nodes.
		c["format"].setValue( GafferImage.Format( 256, 256 ) )

		dc = GafferImage.DeleteChannels()
		scriptNode.addChild( dc )
		dc["in"].setInput( c["out"] )
		dc["mode"].setValue( GafferImage.DeleteChannels.Mode.Keep )
		dc["channels"].setValue( "A" )
		self.assertEqual( list( dc["out"]["channelNames"].getValue() ), [ "A" ] )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( dc["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		n.createPluginInstance()
		n["parameters"]["scale"].setValue( 2.0 )

		# `BasicGainPlugin` describes RGBA output clips, so the output
		# includes RGB channels even though the input is A-only.
		channels = list( n["out"]["channelNames"].getValue() )
		self.assertEqual( channels, [ "R", "G", "B", "A" ] )
		origin = imath.V2i( 0 )
		for ch in [ "R", "G", "B", "A" ] :
			tile = n["out"].channelData( ch, origin )
			self.assertEqual( len( tile ), n["out"].tileSize() * n["out"].tileSize() )
		# Gain applies to the alpha channel: output is twice the input.
		source = dc["out"].channelData( "A", origin )
		alpha = n["out"].channelData( "A", origin )
		diff = max( abs( o - 2.0 * s ) for o, s in zip( alpha, source ) )
		self.assertLess( diff, 1e-6 )

	def testRgbInputAlphaInjected( self ) :

		# When the input has no Alpha channel, `readPlugToRGBA` injects
		# alpha = 1.0 into the OFX buffer. Verify that the injected
		# alpha is processed correctly by the plugin.

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 128, 128 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )

		dc = GafferImage.DeleteChannels()
		s.addChild( dc )
		dc["in"].setInput( cb["out"] )
		dc["mode"].setValue( GafferImage.DeleteChannels.Mode.Keep )
		dc["channels"].setValue( "R G B" )
		self.assertEqual( list( dc["out"]["channelNames"].getValue() ), [ "R", "G", "B" ] )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( dc["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		self.assertTrue( n.createPluginInstance() )
		n["parameters"]["scale"].setValue( 2.0 )

		# `BasicGain` multiplies all channels by `scale`.
		# The input has no A, so injected A = 1.0 becomes output A = 2.0.
		dw = n["out"]["dataWindow"].getValue()
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "A", dw ).sample( 0, 0 ), 2.0, places = 5
		)

		# R/G/B should be doubled as usual.
		sR = GafferImage.Sampler( n["out"], "R", dw )
		sInR = GafferImage.Sampler( cb["out"], "R", dw )
		self.assertAlmostEqual( sR.sample( 0, 0 ), sInR.sample( 0, 0 ) * 2.0, places = 5 )

	# -----------------------------------------------------------------------
	# Views
	# -----------------------------------------------------------------------

	def testCancellationDoesNotPoisonCache( self ) :

		# Tiled path: `BasicGain` is a tiled filter.
		# A cancelled Gaffer pull inside `fetchInputImage` should propagate
		# `IECore.Cancelled`, and subsequent renders should return correct
		# data.
		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 128, 128 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		self.assertTrue( n.createPluginInstance() )

		# Warm-up render: fill the input cache so the actual test
		# exercises the OFX pull path, not the upstream Gaffer cache.
		warmup = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertGreater( len( warmup ), 0 )

		# Cancel the next compute.
		canceller = IECore.Canceller()
		canceller.cancel()
		context = Gaffer.Context( s.context(), canceller )
		with context :
			with self.assertRaises( IECore.Cancelled ) :
				n["out"].channelData( "R", imath.V2i( 0 ) )

		# After the cancelled compute, the cache should not contain a
		# black or stale tile. A subsequent pull should return correct
		# values.
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		nonZero = sum( 1 for v in tile if abs( v ) > 1e-6 )
		self.assertGreater( nonZero, 0 )

		# Verify the node's rendering flag was correctly reset.
		self.assertFalse( n.rendering() )

	def testParallelTileRendering( self ) :

		if os.cpu_count() == 1 :
			self.skipTest( "single-core" )

		s = Gaffer.ScriptNode()
		c = GafferImage.Constant()
		s.addChild( c )
		c["format"].setValue( GafferImage.Format( 2048, 2048 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( c["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		# `ImageAlgo.image` uses `parallelProcessTiles` internally.
		GafferImage.ImageAlgo.image( n["out"] )

	def testParallelRenderStress( self ) :

		# `InstanceSafe` stress: concurrent tiles must match serial.
		# `BasicGain` is `InstanceSafe`; parallel pulls must equal serial.
		import threading
		s = Gaffer.ScriptNode()
		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )
		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		self.assertTrue( n.loadPlugin( "uk.co.thefoundry.BasicGainPlugin", True ) )
		n["parameters"]["scale"].setValue( 2.0 )

		dw = n["out"]["dataWindow"].getValue()
		serial = [ GafferImage.Sampler( n["out"], "R", dw ).sample( x, y ) for x, y in [ ( 0, 0 ), ( 64, 64 ), ( 128, 128 ) ] ]

		errors = []
		def worker() :
			try :
				for _ in range( 5 ) :
					t = n["out"].channelData( "R", imath.V2i( 0 ) )
					if len( t ) != n["out"].tileSize() * n["out"].tileSize() :
						errors.append( "bad tile len" )
			except Exception as e :
				errors.append( str( e ) )

		threads = [ threading.Thread( target = worker ) for _ in range( 4 ) ]
		for t in threads :
			t.start()
		for t in threads :
			t.join()
		self.assertEqual( errors, [] )
		parallel = [ GafferImage.Sampler( n["out"], "R", dw ).sample( x, y ) for x, y in [ ( 0, 0 ), ( 64, 64 ), ( 128, 128 ) ] ]
		for a, b in zip( serial, parallel ) :
			self.assertAlmostEqual( a, b, places = 5 )

	def testGainAt640x640( self ) :

		scriptNode = Gaffer.ScriptNode()
		c = GafferImage.Checkerboard()
		scriptNode.addChild( c )
		c["format"].setValue( GafferImage.Format( 640, 640 ) )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( c["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		n.createPluginInstance()
		n["parameters"]["scale"].setValue( 2.0 )

		for tx in [ 0, 128, 256, 384, 512 ] :
			for ty in [ 0, 128, 256, 384, 512 ] :
				origin = imath.V2i( tx, ty )
				tile = n["out"].channelData( "R", origin )
				self.assertEqual( len( tile ), n["out"].tileSize() * n["out"].tileSize() )
				source = c["out"].channelData( "R", origin )
				self.assertEqual( len( tile ), len( source ) )
				diff = max( abs( o - 2.0 * s ) for o, s in zip( tile, source ) )
				self.assertLess( diff, 1e-6 )

	def testBasicGainScale( self ) :

		scriptNode = Gaffer.ScriptNode()

		const = GafferImage.Constant()
		scriptNode.addChild( const )
		const["format"].setValue( GafferImage.Format( 128, 128 ) )
		const["color"].setValue( imath.Color4f( 0.25, 0.50, 0.75, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( const["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		self.assertTrue( n.createPluginInstance() )

		dw = n["out"]["dataWindow"].getValue()
		tileSize = n["out"].tileSize()

		# `scale = 2.0` should double the values.
		n["parameters"]["scale"].setValue( 2.0 )
		tileR = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tileR ), tileSize * tileSize )
		sR = GafferImage.Sampler( n["out"], "R", dw )
		sG = GafferImage.Sampler( n["out"], "G", dw )
		sB = GafferImage.Sampler( n["out"], "B", dw )
		sA = GafferImage.Sampler( n["out"], "A", dw )
		self.assertAlmostEqual( sR.sample( 0, 0 ), 0.5, places = 5 )
		self.assertAlmostEqual( sG.sample( 0, 0 ), 1.0, places = 5 )
		self.assertAlmostEqual( sB.sample( 0, 0 ), 1.5, places = 5 )
		self.assertAlmostEqual( sA.sample( 0, 0 ), 2.0, places = 5 )

		# `scale = 0.5` should halve the values.
		# Create new samplers to avoid stale tile caches.
		n["parameters"]["scale"].setValue( 0.5 )
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "R", dw ).sample( 0, 0 ), 0.125, places = 5
		)
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "G", dw ).sample( 0, 0 ), 0.25, places = 5
		)
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "B", dw ).sample( 0, 0 ), 0.375, places = 5
		)

	def testChainedOFXNodes( self ) :

		scriptNode = Gaffer.ScriptNode()
		c = GafferImage.Checkerboard()
		scriptNode.addChild( c )
		c["format"].setValue( GafferImage.Format( 640, 640 ) )

		invert = GafferOFX.OFXImageNode()
		scriptNode.addChild( invert )
		invert["in"].setInput( c["out"] )
		invert["pluginId"].setValue( "net.sf.openfx.Invert" )
		invert.createPluginInstance()

		blur = GafferOFX.OFXImageNode()
		scriptNode.addChild( blur )
		blur["in"].setInput( invert["out"] )
		blur["pluginId"].setValue( "uk.co.thefoundry.BoxBlurPlugin" )
		blur.createPluginInstance()
		blur["parameters"]["size"].setValue( 10 )

		gain = GafferOFX.OFXImageNode()
		scriptNode.addChild( gain )
		gain["in"].setInput( blur["out"] )
		gain["pluginId"].setValue( "uk.co.thefoundry.BasicGainPlugin" )
		gain.createPluginInstance()
		gain["parameters"]["scale"].setValue( 2.0 )

		changed = 0.0
		for tx in [ 0, 128, 256, 384, 512 ] :
			for ty in [ 0, 128, 256, 384, 512 ] :
				origin = imath.V2i( tx, ty )
				invertTile = invert["out"].channelData( "R", origin )
				blurTile = blur["out"].channelData( "R", origin )
				tile = gain["out"].channelData( "R", origin )
				self.assertEqual( len( tile ), gain["out"].tileSize() * gain["out"].tileSize() )
				self.assertEqual( len( tile ), len( blurTile ) )
				# Gain stage composes exactly over the blur output, proving
				# values flow through the OFX-to-OFX connection.
				diff = max( abs( o - 2.0 * b ) for o, b in zip( tile, blurTile ) )
				self.assertLess( diff, 1e-6 )
				changed = max(
					changed,
					max( abs( b - i ) for b, i in zip( blurTile, invertTile ) )
				)
		# Blur stage transforms its input rather than passing it through.
		self.assertGreater( changed, 0.0 )

	def testInvertPlugin( self ) :

		# Use the Natron `Invert`, which supports float bit depth.
		scriptNode = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		scriptNode.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )
		cb["colorB"].setValue( imath.Color4f( 0.8, 0.9, 0.3, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		dw = n["out"]["dataWindow"].getValue()
		tileSize = n["out"].tileSize()
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tile ), tileSize * tileSize )

		# `InvertExample`: `out = 1.0 - in`.
		sIn = GafferImage.Sampler( cb["out"], "R", dw )
		sOut = GafferImage.Sampler( n["out"], "R", dw )
		for x, y in [ ( 0, 0 ), ( 64, 64 ), ( 128, 128 ), ( 192, 192 ) ] :
			self.assertAlmostEqual( sOut.sample( x, y ), 1.0 - sIn.sample( x, y ), places = 5 )

		# The Natron `Invert` describes a `Mask` clip, exposed as `mask`
		# but left unconnected here, in which case it inverts fully. Pin
		# the descriptor parameters and check metadata pulls succeed.
		n2 = GafferOFX.OFXImageNode()
		scriptNode.addChild( n2 )
		n2["in"].setInput( cb["out"] )
		n2["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n2.createPluginInstance() )
		dw2 = n2["out"]["dataWindow"].getValue()
		self.assertGreater( dw2.size().x, 0 )
		self.assertGreater( dw2.size().y, 0 )
		self.assertEqual(
			list( n2["parameters"].keys() ),
				[ "NatronOfxParamProcessR", "NatronOfxParamProcessG", "NatronOfxParamProcessB",
				"NatronOfxParamProcessA", "premult", "premultChannel", "maskInvert", "mix",
				"premultChanged" ]
		)

	def testBoxBlurPlugin( self ) :

		scriptNode = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		scriptNode.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )

		n = GafferOFX.OFXImageNode()
		scriptNode.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "uk.co.thefoundry.BoxBlurPlugin" )
		self.assertTrue( n.createPluginInstance() )

		dw = n["out"]["dataWindow"].getValue()
		tileSize = n["out"].tileSize()

		# The default `size = 5` should produce valid tiles.
		tile = n["out"].channelData( "R", imath.V2i( 0 ) )
		self.assertEqual( len( tile ), tileSize * tileSize )

		# Different size values produce different results.
		n["parameters"]["size"].setValue( 1 )
		val1 = GafferImage.Sampler( n["out"], "R", dw ).sample( 128, 128 )
		n["parameters"]["size"].setValue( 20 )
		val20 = GafferImage.Sampler( n["out"], "R", dw ).sample( 128, 128 )
		self.assertNotEqual( val1, val20, "Different blur sizes should differ" )

	def testMaskDisconnectedEqualsFullEffect( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		dw = n["out"]["dataWindow"].getValue()
		sIn = GafferImage.Sampler( cb["out"], "R", dw )
		sOut = GafferImage.Sampler( n["out"], "R", dw )
		self.assertAlmostEqual( sOut.sample( 0, 0 ), 1.0 - sIn.sample( 0, 0 ), places = 5 )

	def testMaskBlackEqualsPassthrough( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 256, 256 ) )
		mask["color"].setValue( imath.Color4f( 0, 0, 0, 0 ) )
		n["mask"].setInput( mask["out"] )

		dw = n["out"]["dataWindow"].getValue()
		sOut = GafferImage.Sampler( n["out"], "R", dw )
		sIn = GafferImage.Sampler( cb["out"], "R", dw )
		self.assertAlmostEqual( sOut.sample( 0, 0 ), sIn.sample( 0, 0 ), places = 5 )

	def testMaskDisconnectAfterConnect( self ) :

		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 256, 256 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 256, 256 ) )

		# Connect a black mask, which makes the node pass through.
		mask["color"].setValue( imath.Color4f( 0, 0, 0, 0 ) )
		n["mask"].setInput( mask["out"] )
		dw = n["out"]["dataWindow"].getValue()
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "R", dw ).sample( 0, 0 ),
			GafferImage.Sampler( cb["out"], "R", dw ).sample( 0, 0 ),
			places = 5
		)

		# Disconnect the mask to return to a full invert.
		n["mask"].setInput( None )
		self.assertAlmostEqual(
			GafferImage.Sampler( n["out"], "R", dw ).sample( 0, 0 ),
			1.0 - GafferImage.Sampler( cb["out"], "R", dw ).sample( 0, 0 ),
			places = 5
		)

	def testMaskGeometryFullResolution( self ) :

		# Regression test: the mask clip's image must report the same
		# components and stride as its buffer layout. Reporting `Alpha` (the
		# mask clip's negotiated component) over an RGBA-interleaved buffer
		# made plugins compute `pixelBytes = 4` against a
		# `rowBytes = width * 16` stride, reading every fourth float. Masks
		# appeared at quarter horizontal resolution, producing incorrect
		# values at square boundaries.
		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 128, 128 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )
		cb["colorB"].setValue( imath.Color4f( 0.9, 0.1, 0.3, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		# Mask with coverage in the A channel (Gaffer's mask convention).
		mask = GafferImage.Checkerboard()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 128, 128 ) )
		mask["colorA"].setValue( imath.Color4f( 0.1, 0.1, 0.1, 0.3 ) )
		mask["colorB"].setValue( imath.Color4f( 0.5, 0.5, 0.5, 0.8 ) )
		n["mask"].setInput( mask["out"] )

		dw = n["out"]["dataWindow"].getValue()
		sIn = GafferImage.Sampler( cb["out"], "R", dw )
		sMask = GafferImage.Sampler( mask["out"], "A", dw )
		sOut = GafferImage.Sampler( n["out"], "R", dw )

		# `out = m * ( 1 - src ) + ( 1 - m ) * src` ( `mix = 1`,
		# `maskInvert = 0` ). Sample across square boundaries. Positions
		# like `x = 33` read the mask at `x = 8` with the quarter-resolution
		# bug.
		for y in [ 0, 16, 63 ] :
			for x in [ 0, 1, 15, 16, 31, 32, 33, 47, 63, 64, 65, 80, 96, 112, 127 ] :
				m = sMask.sample( x, y )
				src = sIn.sample( x, y )
				self.assertAlmostEqual(
					sOut.sample( x, y ), m * ( 1.0 - src ) + ( 1.0 - m ) * src,
					places = 4, msg = f"mask geometry mismatch at ({x},{y})"
				)

	def testMaskAlphaChannelUsed( self ) :

		# Masks are sampled from the A channel, not R, matching the Gaffer
		# convention used by `Grade` and `ColorCorrect` mask inputs.
		s = Gaffer.ScriptNode()

		cb = GafferImage.Checkerboard()
		s.addChild( cb )
		cb["format"].setValue( GafferImage.Format( 128, 128 ) )
		cb["colorA"].setValue( imath.Color4f( 0.2, 0.4, 0.6, 1.0 ) )

		n = GafferOFX.OFXImageNode()
		s.addChild( n )
		n["in"].setInput( cb["out"] )
		n["pluginId"].setValue( "net.sf.openfx.Invert" )
		self.assertTrue( n.createPluginInstance() )

		# `R = 0` everywhere, but `A = 1`: must invert (alpha-driven mask).
		mask = GafferImage.Constant()
		s.addChild( mask )
		mask["format"].setValue( GafferImage.Format( 128, 128 ) )
		mask["color"].setValue( imath.Color4f( 0, 0, 0, 1 ) )
		n["mask"].setInput( mask["out"] )

		dw = n["out"]["dataWindow"].getValue()

		# Note: a `Sampler` caches its tiles at construction, so a fresh
		# sampler is required after each mask change.
		sIn = GafferImage.Sampler( cb["out"], "R", dw )
		sOut = GafferImage.Sampler( n["out"], "R", dw )
		self.assertAlmostEqual( sOut.sample( 0, 0 ), 1.0 - sIn.sample( 0, 0 ), places = 5 )

		# `R = 1` everywhere, but `A = 0`: must pass through.
		mask["color"].setValue( imath.Color4f( 1, 1, 1, 0 ) )
		sOut = GafferImage.Sampler( n["out"], "R", dw )
		self.assertAlmostEqual( sOut.sample( 0, 0 ), sIn.sample( 0, 0 ), places = 5 )

if __name__ == "__main__" :
	unittest.main()
