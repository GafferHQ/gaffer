##########################################################################
#
#  Copyright (c) 2024, Cinesite VFX Ltd. All rights reserved.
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

import inspect
import os
import pathlib
import struct
import subprocess
import unittest

import imath

import IECore
import IECoreScene

import Gaffer
import GafferTest
import GafferImage
import GafferScene
import GafferSceneTest

## \todo Transfer more tests from subclasses to this base class, so that we
# run them for all renderers.
class RenderTest( GafferSceneTest.SceneTestCase ) :

	# Derived classes should set `renderer` to the name of the renderer
	# to be tested.
	renderer = None
	# And set this to the file extension used for scene description, if
	# scene description is supported.
	sceneDescriptionSuffix = None
	# May be filled with types that aren't supported as `header:*` output
	# metadata parameters.
	unsupportedOutputMetadataTypes = []
	# Derived classes should set this to `True` for renderers which implement
	# the `pointInstancer()` call, so that it is tested.
	## \todo Flip this to `True` by default, and make derived classes opt out.
	pointInstancerSupported = False
	# May be set to `True` to enable tests involving OSL surface shaders.
	oslSurfaceSupported = False

	@classmethod
	def setUpClass( cls ) :

		GafferSceneTest.SceneTestCase.setUpClass()

		if cls.renderer is None :
			# We expect derived classes to set the renderer, and will
			# run the tests there.
			raise unittest.SkipTest( "No renderer available" )

	def testOutputDirectoryCreation( self ) :

		s = Gaffer.ScriptNode()
		s["variables"].addChild( Gaffer.NameValuePlug( "renderDirectory", ( self.temporaryDirectory() / "renderTest" ).as_posix() ) )

		s["plane"] = GafferScene.Plane()

		s["outputs"] = GafferScene.Outputs()
		s["outputs"]["in"].setInput( s["plane"]["out"] )
		s["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				"$renderDirectory/test.####.exr",
				"exr",
				"rgba",
				{}
			)
		)

		s["render"] = GafferScene.Render()
		s["render"]["renderer"].setValue( self.renderer )
		s["render"]["in"].setInput( s["outputs"]["out"] )

		self.assertFalse( ( self.temporaryDirectory() / "renderTest" ).exists() )
		self.assertFalse( ( self.temporaryDirectory() / "renderTest" / "test.0001.exr" ).exists() )

		for i in range( 0, 2 ) : # Test twice, to check we can cope with the directory already existing.

			with s.context() :
				s["render"]["task"].execute()

			self.assertTrue( ( self.temporaryDirectory() / "renderTest" ).exists() )
			self.assertTrue( ( self.temporaryDirectory() / "renderTest" / "test.0001.exr" ).exists() )

	def testHash( self ) :

		c = Gaffer.Context()
		c.setFrame( 1 )
		c2 = Gaffer.Context()
		c2.setFrame( 2 )

		s = Gaffer.ScriptNode()
		s["plane"] = GafferScene.Plane()
		s["outputs"] = GafferScene.Outputs()
		s["outputs"]["in"].setInput( s["plane"]["out"] )
		s["outputs"].addOutput( "beauty", IECoreScene.Output( "$renderDirectory/test.####.exr", "exr", "rgba", {} ) )
		s["render"] = GafferScene.Render()
		s["render"]["renderer"].setValue( self.renderer )

		# no input scene produces no effect
		self.assertEqual( s["render"].hash( c ), IECore.MurmurHash() )

		# now there's an scene to render, we get some output
		s["render"]["in"].setInput( s["outputs"]["out"] )
		self.assertNotEqual( s["render"].hash( c ), IECore.MurmurHash() )

		# output varies by time
		self.assertNotEqual( s["render"].hash( c ), s["render"].hash( c2 ) )

		# output varies by new Context entries
		current = s["render"].hash( c )
		c["renderDirectory"] = ( self.temporaryDirectory() / "renderTest" ).as_posix()
		self.assertNotEqual( s["render"].hash( c ), current )

		# output varies by changed Context entries
		current = s["render"].hash( c )
		c["renderDirectory"] = ( self.temporaryDirectory() / "renderTest2" ).as_posix()
		self.assertNotEqual( s["render"].hash( c ), current )

		# output doesn't vary by ui Context entries
		current = s["render"].hash( c )
		c["ui:something"] = "alterTheUI"
		self.assertEqual( s["render"].hash( c ), current )

		# also varies by input node
		current = s["render"].hash( c )
		s["render"]["in"].setInput( s["plane"]["out"] )
		self.assertNotEqual( s["render"].hash( c ), current )

	def testSceneTranslationOnly( self ) :

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output(
				( self.temporaryDirectory() / "test.exr" ).as_posix(),
				"exr",
				"rgba",
				{}
			)
		)

		render = GafferScene.Render()
		render["in"].setInput( outputs["out"] )
		render["mode"].setValue( render.Mode.RenderMode )
		render["renderer"].setValue( self.renderer )

		with Gaffer.Context() as context :
			context["scene:render:sceneTranslationOnly"] = IECore.BoolData( True )
			render["task"].execute()

		self.assertFalse( ( self.temporaryDirectory() / "test.exr" ).exists() )

	def testRenderMode( self ) :

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output(
				( self.temporaryDirectory() / "test.exr" ).as_posix(),
				"exr",
				"rgba",
				{}
			)
		)

		render = GafferScene.Render()
		render["in"].setInput( outputs["out"] )
		render["mode"].setValue( render.Mode.RenderMode )
		render["renderer"].setValue( self.renderer )

		render["task"].execute()
		self.assertTrue( ( self.temporaryDirectory() / "test.exr" ).exists() )

	def testSceneDescriptionMode( self ) :

		if self.sceneDescriptionSuffix is None :
			raise unittest.SkipTest( "Scene description not supported" )

		plane = GafferScene.Plane()

		render = GafferScene.Render()
		render["in"].setInput( plane["out"] )
		render["mode"].setValue( render.Mode.SceneDescriptionMode )
		render["fileName"].setValue( ( self.temporaryDirectory() / "subdirectory" / f"test{self.sceneDescriptionSuffix}" ) )
		render["renderer"].setValue( self.renderer )

		for i in range( 0, 2 ) : # Test twice, to check we can cope with the directory already existing.

			render["task"].execute()
			self.assertTrue( pathlib.Path( render["fileName"].getValue() ).exists() )

	def testExecute( self ) :

		if self.sceneDescriptionSuffix is None :
			raise unittest.SkipTest( "Scene description not supported" )

		s = Gaffer.ScriptNode()

		s["plane"] = GafferScene.Plane()
		s["render"] = GafferScene.Render()
		s["render"]["mode"].setValue( s["render"].Mode.SceneDescriptionMode )
		s["render"]["renderer"].setValue( self.renderer )
		s["render"]["fileName"].setValue( ( self.temporaryDirectory() / f"test.#{self.sceneDescriptionSuffix}" ) )
		s["render"]["in"].setInput( s["plane"]["out"] )

		scriptFileName = self.temporaryDirectory() / "test.gfr"
		s["fileName"].setValue( scriptFileName )
		s.save()

		subprocess.check_call(
			f"gaffer execute {scriptFileName} -frames 1-3",
			shell=True,
		)

		for i in range( 1, 4 ) :
			self.assertTrue( ( self.temporaryDirectory() / f"test.{i}{self.sceneDescriptionSuffix}" ).exists() )

	def testRendererOption( self ) :

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output(
				( self.temporaryDirectory() / "test.exr" ).as_posix(),
				"exr",
				"rgba",
				{}
			)
		)

		customOptions = GafferScene.CustomOptions()
		customOptions["in"].setInput( outputs["out"] )
		customOptions["options"].addChild( Gaffer.NameValuePlug( "render:defaultRenderer", self.renderer ) )

		render = GafferScene.Render()
		render["in"].setInput( customOptions["out"] )
		render["mode"].setValue( render.Mode.RenderMode )
		self.assertEqual( render["renderer"].getValue(), "" )

		render["task"].execute()
		self.assertTrue( ( self.temporaryDirectory() / "test.exr" ).exists() )

	def testDefaultRendererOption( self ) :

		standardOptions = GafferScene.StandardOptions()

		render = GafferScene.Render()
		render["in"].setInput( standardOptions["out"] )
		self.assertEqual( render["renderer"].getValue(), "" )

		standardOptions["options"]["render:defaultRenderer"]["enabled"].setValue( True )
		standardOptions["options"]["render:defaultRenderer"]["value"].setValue( self.renderer )

		self.assertEqual( render["out"].globals()["option:render:defaultRenderer"].value, self.renderer )

		render["renderer"].setValue( "Other" )
		self.assertEqual( render["out"].globals()["option:render:defaultRenderer"].value, self.renderer )

		standardOptions["options"]["render:defaultRenderer"]["enabled"].setValue( False )
		self.assertEqual( render["out"].globals()["option:render:defaultRenderer"].value, "Other" )

		render["renderer"].setValue( self.renderer )
		self.assertEqual( render["out"].globals()["option:render:defaultRenderer"].value, self.renderer )

	def testNoRenderer( self ) :

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output(
				( self.temporaryDirectory() / "test.exr" ).as_posix(),
				"exr",
				"rgba",
				{}
			)
		)

		render = GafferScene.Render()
		render["in"].setInput( outputs["out"] )
		render["mode"].setValue( render.Mode.RenderMode )
		self.assertEqual( render["renderer"].getValue(), "" )

		self.assertEqual( render["task"].hash(), IECore.MurmurHash() )

		render["task"].execute()
		self.assertFalse( ( self.temporaryDirectory() / "test.exr" ).exists() )

	def testResolvedRenderer( self ) :

		standardOptions = GafferScene.StandardOptions()

		render = GafferScene.Render()
		render["in"].setInput( standardOptions["out"] )
		self.assertEqual( render["renderer"].getValue(), "" )
		self.assertEqual( render["resolvedRenderer"].getValue(), "" )

		standardOptions["options"]["render:defaultRenderer"]["enabled"].setValue( True )
		standardOptions["options"]["render:defaultRenderer"]["value"].setValue( self.renderer )
		self.assertEqual( render["resolvedRenderer"].getValue(), self.renderer )

		render["renderer"].setValue( "Other" )
		self.assertEqual( render["resolvedRenderer"].getValue(), "Other" )

	def testRenderSignals( self ) :

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output(
				str( self.temporaryDirectory() / "test.exr" ),
				"exr",
				"rgba",
				{}
			)
		)

		preCS = GafferTest.CapturingSlot( GafferScene.Render.preRenderSignal() )
		postCS = GafferTest.CapturingSlot( GafferScene.Render.postRenderSignal() )

		render = GafferScene.Render()
		render["task"].execute()
		self.assertEqual( len( preCS ), 0 )
		self.assertEqual( len( postCS ), 0 )

		render["in"].setInput( outputs["out"] )
		render["task"].execute()
		self.assertEqual( len( preCS ), 0 )
		self.assertEqual( len( postCS ), 0 )

		render["renderer"].setValue( self.renderer )
		render["task"].execute()
		self.assertEqual( len( preCS ), 1 )
		self.assertEqual( len( postCS ), 1 )
		self.assertEqual( preCS[0], ( render, ) )
		self.assertEqual( postCS[0], ( render, ) )

		with Gaffer.Context() as context :
			context["scene:render:sceneTranslationOnly"] = IECore.BoolData( True )
			render["task"].execute()

		self.assertEqual( len( preCS ), 2 )
		self.assertEqual( len( postCS ), 2 )
		self.assertEqual( preCS[1], ( render, ) )
		self.assertEqual( postCS[1], ( render, ) )

	def testLightLinking( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		script["shader"], unused, shaderOut = self._createDiffuseShader()

		for label, color in {
			"red" : imath.Color3f( 1, 0, 0 ),
			"green" : imath.Color3f( 0, 1, 0 ),
		}.items() :

			light, colorPlug = self._createPointLight()
			light["name"].setValue( f"{label}Light" )
			colorPlug.setValue( color )
			light["transform"]["translate"]["z"].setValue( 1 )
			script[f"{label}Light"] = light

			plane = GafferScene.Plane()
			plane["name"].setValue( f"{label}Plane" )
			plane["transform"]["translate"].setValue( color )
			script[f"{label}Plane"] = plane

			assignment = GafferScene.ShaderAssignment()
			assignment["in"].setInput( plane["out"] )
			assignment["shader"].setInput( shaderOut )
			script[f"{label}Assignment"] = assignment

			attributes = GafferScene.StandardAttributes()
			attributes["attributes"]["linkedLights"]["enabled"].setValue( True )
			attributes["attributes"]["linkedLights"]["value"].setValue( f"/{label}Light" )
			attributes["in"].setInput( assignment["out"] )
			script[f"{label}Attributes"] = attributes

			script["parent"]["children"].next().setInput( light["out"] )
			script["parent"]["children"].next().setInput( attributes["out"] )

		imagePath = ( self.temporaryDirectory() / "test.exr" )
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba",
			)
		)
		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )
		script["options"]["in"].setInput( script["outputs"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["options"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		sampler["pixel"].setValue( imath.V2f( 320, 370 ) )
		self.assertEqual( sampler["color"]["r"].getValue(), 0 )
		self.assertGreater( sampler["color"]["g"].getValue(), 0.02 )

		sampler["pixel"].setValue( imath.V2f( 455, 232 ) )
		self.assertGreater( sampler["color"]["r"].getValue(), 0.02 )
		self.assertEqual( sampler["color"]["g"].getValue(), 0 )

	def testLightLinkingWithExclusions( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		script["shader"], unused, shaderOut = self._createDiffuseShader()

		for label, excluded, color in (
			( "red", "green", imath.Color3f( 1, 0, 0 ) ),
			( "green", "red", imath.Color3f( 0, 1, 0 ) ),
		) :

			light, colorPlug = self._createPointLight()
			light["name"].setValue( f"{label}Light" )
			colorPlug.setValue( color )
			light["transform"]["translate"]["z"].setValue( 1 )
			script[f"{label}Light"] = light

			plane = GafferScene.Plane()
			plane["name"].setValue( f"{label}Plane" )
			plane["transform"]["translate"].setValue( color )
			script[f"{label}Plane"] = plane

			assignment = GafferScene.ShaderAssignment()
			assignment["in"].setInput( plane["out"] )
			assignment["shader"].setInput( shaderOut )
			script[f"{label}Assignment"] = assignment

			attributes = GafferScene.StandardAttributes()
			attributes["attributes"]["linkedLights:exclusions"]["enabled"].setValue( True )
			attributes["attributes"]["linkedLights:exclusions"]["value"].setValue( f"/{excluded}Light" )
			attributes["in"].setInput( assignment["out"] )
			script[f"{label}Attributes"] = attributes

			script["parent"]["children"].next().setInput( light["out"] )
			script["parent"]["children"].next().setInput( attributes["out"] )

		imagePath = ( self.temporaryDirectory() / "test.exr" )
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba",
			)
		)
		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )
		script["options"]["in"].setInput( script["outputs"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["options"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		sampler["pixel"].setValue( imath.V2f( 320, 370 ) )
		self.assertEqual( sampler["color"]["r"].getValue(), 0 )
		self.assertGreater( sampler["color"]["g"].getValue(), 0.02 )

		sampler["pixel"].setValue( imath.V2f( 455, 232 ) )
		self.assertGreater( sampler["color"]["r"].getValue(), 0.02 )
		self.assertEqual( sampler["color"]["g"].getValue(), 0 )

	def testShadowLinking( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		script["shader"], unused, shaderOut = self._createDiffuseShader()

		script["plane"] = GafferScene.Plane()
		script["plane"]["dimensions"].setValue( imath.V2f( 10 ) )
		script["assignment"] = GafferScene.ShaderAssignment()
		script["assignment"]["in"].setInput( script["plane"]["out"] )
		script["assignment"]["shader"].setInput( shaderOut )
		script["parent"]["children"].next().setInput( script["assignment"]["out"] )

		for label, color in {
			"red" : imath.Color3f( 1, 0, 0 ),
			"green" : imath.Color3f( 0, 1, 0 ),
		}.items() :

			light, colorPlug = self._createDistantLight()
			light["name"].setValue( f"{label}Light" )
			colorPlug.setValue( color )
			light["transform"]["translate"]["z"].setValue( 10 )
			script[f"{label}Light"] = light
			script["parent"]["children"].next().setInput( light["out"] )

		for index, shadowedLights in enumerate( [ None, "", "/redLight", "/greenLight", "defaultLights" ] ) :

			sphere = GafferScene.Sphere()
			sphere["radius"].setValue( 0.5 )
			sphere["transform"]["translate"]["x"].setValue( index - 2 )
			sphere["transform"]["translate"]["z"].setValue( 5 )
			script.addChild( sphere )

			assignment = GafferScene.ShaderAssignment()
			assignment["in"].setInput( sphere["out"] )
			assignment["shader"].setInput( shaderOut )
			script.addChild( assignment )

			attributes = GafferScene.CustomAttributes()
			attributes["in"].setInput( assignment["out"] )
			attributes["attributes"].addChild(
				Gaffer.NameValuePlug( self._cameraVisibilityAttribute(), False, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
			)

			if shadowedLights is not None :
				attributes["attributes"].addChild(
					Gaffer.NameValuePlug( "shadowedLights", shadowedLights, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
				)

			script["parent"]["children"].next().setInput( attributes["out"] )
			script.addChild( attributes )

		imagePath = self.temporaryDirectory() / "test.exr"
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba",
			)
		)
		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		for x, expectedColor in {
			47 : imath.Color4f( 0, 0, 0, 1 ),
			186 : imath.Color4f( 1, 1, 0, 1 ),
			320 : imath.Color4f( 0, 1, 0, 1 ),
			454 : imath.Color4f( 1, 0, 0, 1 ),
			592 : imath.Color4f( 0, 0, 0, 1 ),
		}.items() :

			sampler["pixel"].setValue( imath.V2f( x, 240 ) )
			c = sampler["color"].getValue()
			m = max( c.r, c.g )
			if m :
				c.r /= m # Normalize so light intensity/falloff is irrelevant
				c.g /= m
			self.assertEqualWithAbsError( c, expectedColor, 0.001, f"(x == {x})" )

	def testShadowLinkingExclusions( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		script["shader"], unused, shaderOut = self._createDiffuseShader()

		script["plane"] = GafferScene.Plane()
		script["plane"]["dimensions"].setValue( imath.V2f( 10 ) )
		script["assignment"] = GafferScene.ShaderAssignment()
		script["assignment"]["in"].setInput( script["plane"]["out"] )
		script["assignment"]["shader"].setInput( shaderOut )
		script["parent"]["children"].next().setInput( script["assignment"]["out"] )

		for label, color in {
			"red" : imath.Color3f( 1, 0, 0 ),
			"green" : imath.Color3f( 0, 1, 0 ),
		}.items() :

			light, colorPlug = self._createDistantLight()
			light["name"].setValue( f"{label}Light" )
			colorPlug.setValue( color )
			light["transform"]["translate"]["z"].setValue( 10 )
			script[f"{label}Light"] = light
			script["parent"]["children"].next().setInput( light["out"] )

		for index, shadowedLightsExclusions in enumerate( [ "", " ", "/redLight", "/greenLight", "defaultLights" ] ) :

			sphere = GafferScene.Sphere()
			sphere["radius"].setValue( 0.5 )
			sphere["transform"]["translate"]["x"].setValue( index - 2 )
			sphere["transform"]["translate"]["z"].setValue( 5 )
			script.addChild( sphere )

			assignment = GafferScene.ShaderAssignment()
			assignment["in"].setInput( sphere["out"] )
			assignment["shader"].setInput( shaderOut )
			script.addChild( assignment )

			attributes = GafferScene.CustomAttributes()
			attributes["in"].setInput( assignment["out"] )
			attributes["attributes"].addChild(
				Gaffer.NameValuePlug( self._cameraVisibilityAttribute(), False, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
			)

			attributes["attributes"].addChild(
				Gaffer.NameValuePlug( "shadowedLights:exclusions", shadowedLightsExclusions, flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
			)

			script["parent"]["children"].next().setInput( attributes["out"] )
			script.addChild( attributes )

		imagePath = self.temporaryDirectory() / "test.exr"
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba",
			)
		)
		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		for x, expectedColor in {
			47 : imath.Color4f( 0, 0, 0, 1 ),
			186 : imath.Color4f( 0, 0, 0, 1 ),
			320 : imath.Color4f( 1, 0, 0, 1 ),
			454 : imath.Color4f( 0, 1, 0, 1 ),
			592 : imath.Color4f( 1, 1, 0, 1 ),
		}.items() :
			with self.subTest( x = x, expectedColor = expectedColor ) :

				sampler["pixel"].setValue( imath.V2f( x, 240 ) )
				c = sampler["color"].getValue()
				m = max( c.r, c.g )
				if m :
					c.r /= m # Normalize so light intensity/falloff is irrelevant
					c.g /= m
				self.assertEqualWithAbsError( c, expectedColor, 0.001 )

	def testOutputMetadata( self ) :

		script = Gaffer.ScriptNode()

		metadata = {
			"test:int" : IECore.IntData( 1 ),
			"test:float" : IECore.FloatData( 2.5 ),
			"test:string" : IECore.StringData( "foo" ),
			"test:matrix" : IECore.M44fData( imath.M44f( 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 ) ),
		}

		fileName = self.temporaryDirectory() / "test.exr"
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				fileName.as_posix(),
				"exr",
				"rgba",
				{
					f"header:{k}" : v
					for k, v in metadata.items()
				}
			)
		)

		script["render"] = GafferScene.Render()
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["in"].setInput( script["outputs"]["out"] )
		script["render"]["task"].execute()

		imageReader = GafferImage.ImageReader()
		imageReader["fileName"].setValue( fileName )

		for k, v in metadata.items() :
			if type( v ) in self.unsupportedOutputMetadataTypes :
				continue
			self.assertIn( k, imageReader["out"].metadata() )
			self.assertEqual( imageReader["out"].metadata()[k], v )

	def testIDOutput( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		for i in range( 0, 3 ) :

			sphere = GafferScene.Sphere()
			sphere["name"].setValue( f"sphere{i}" )
			sphere["radius"].setValue( 0.5 )
			sphere["transform"]["translate"]["x"].setValue( i - 1 )
			script.addChild( sphere )

			script["parent"]["children"].next().setInput( sphere["out"] )

		imagePath = self.temporaryDirectory() / "test.exr"
		beautyPath = self.temporaryDirectory() / "beauty.exr"
		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				beautyPath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		manifestPath = self.temporaryDirectory() / "manifest.exr"
		script["options"]["options"]["render:manifestFilePath"]["enabled"].setValue( True )
		script["options"]["options"]["render:manifestFilePath"]["value"].setValue( manifestPath )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		with IECore.CapturingMessageHandler() as mh :
			script["render"]["task"].execute()
			self.assertEqual( len( mh.messages ), 1 )
			self.assertEqual( mh.messages[0].message, 'Found render:manifestFilePath option, but the render manifest is not enabled because there is no ID output' )

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( beautyPath )
		self.assertNotIn( "gaffer:renderManifestFilePath", reader["out"].metadata() )

		script["outputs"].addOutput(
			"id",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"float id",
				{
					"layerName" : "id",
					"filter" : "closest",
				},
			)
		)

		script["render"]["task"].execute()

		reader["fileName"].setValue( imagePath )
		manifest = GafferScene.RenderManifest.loadFromImageMetadata( reader["out"].metadata(), "" )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )
		sampler["channels"].setValue( IECore.StringVectorData( [ "id" ] * 4 ) )
		sampler["interpolate"].setValue( False )

		for x, expectedObject in {
			183 : "/sphere0",
			320 : "/sphere1",
			470 : "/sphere2",
		}.items() :

			sampler["pixel"].setValue( imath.V2f( x, 220 ) )
			id = sampler["color"]["r"].getValue()

			# Reinterpret float as int.
			id = struct.pack( "f", id )
			id = struct.unpack( "I", id )[0]

			self.assertEqual( manifest.pathForID( id ), expectedObject )

	def testInstanceIDOutput( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["plane"] = GafferScene.Plane()

		script["filter"] = GafferScene.PathFilter()
		script["filter"]["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )

		script["instancer"] = GafferScene.Instancer()
		script["instancer"]["in"].setInput( script["plane"]["out"] )
		script["instancer"]["prototypes"].setInput( script["plane"]["out"] )
		script["instancer"]["filter"].setInput( script["filter"]["out"] )
		script["instancer"]["encapsulate"].setValue( True )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		script["parent"]["children"][0].setInput( script["instancer"]["out"] )

		imagePath = self.temporaryDirectory() / "test.exr"
		beautyPath = self.temporaryDirectory() / "beauty.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				beautyPath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		script["outputs"].addOutput(
			"instanceID",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"float instanceID",
				{
					"layerName" : "instanceID",
					"filter" : "closest",
				},
			)
		)

		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )
		sampler["channels"].setValue( IECore.StringVectorData( [ "instanceID" ] * 4 ) )
		sampler["interpolate"].setValue( False )

		for pixel, expectedID in {
			imath.V2f( 260, 360 ) : 2,
			imath.V2f( 400, 360 ) : 3,
			imath.V2f( 260, 160 ) : 0,
			imath.V2f( 400, 160 ) : 1,
		}.items() :

			sampler["pixel"].setValue( pixel )
			id = sampler["color"]["r"].getValue()

			# Reinterpret float as int.
			id = struct.pack( "f", id )
			id = struct.unpack( "I", id )[0]

			self.assertEqual( id, expectedID + 1 )

	def testCropWindow( self ) :

		outputPath = self.temporaryDirectory() / "test.exr"
		outputs = GafferScene.Outputs()
		outputs.addOutput( "beauty", IECoreScene.Output( outputPath.as_posix(), "exr", "rgba", {} ) )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( outputs["out"] )
		standardOptions["options"]["render:cropWindow"]["enabled"].setValue( True )
		standardOptions["options"]["render:cropWindow"]["value"]["min"].setValue( imath.V2f( 0.25, 0.5 ) )

		rendererOptions = self._createOptions()
		rendererOptions["in"].setInput( standardOptions["out"] )

		render = GafferScene.Render()
		render["in"].setInput( rendererOptions["out"] )
		render["renderer"].setValue( self.renderer )
		render["task"].execute()

		imageReader = GafferImage.ImageReader()
		imageReader["fileName"].setValue( outputPath )
		self.assertEqual(
			imageReader["out"].dataWindow(),
			imath.Box2i(
				imath.V2i( 160, 0 ),
				imath.V2i( 640, 240 )
			)
		)

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancer( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 4 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, -1, 0 ), imath.V3f( 1, -1, 0 ),
				imath.V3f( 1, 1, 0 ), imath.V3f( -1, 1, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["sphere"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		for prototypeTranslation, pixelOffset in [
			( 0, 0 ),
			( 1, 140 ),
		] :

			script["sphere"]["transform"]["translate"]["x"].setValue( prototypeTranslation )
			script["render"]["task"].execute()
			reader["refreshCount"].setValue( reader["refreshCount"].getValue() + 1 )

			for centre in [
				imath.V2f( 180 + pixelOffset, 102 ),
				imath.V2f( 456 + pixelOffset, 102 ),
				imath.V2f( 179 + pixelOffset, 379 ),
				imath.V2f( 456 + pixelOffset, 379 ),
			] :

				with self.subTest( centre = centre, prototypeTranslation = prototypeTranslation ) :

					# Assert there's an instance where we expect it.
					sampler["pixel"].setValue( centre )
					self.assertEqual( sampler["color"]["a"].getValue(), 1 )
					# And that it's not a fluke by asserting there is empty
					# space around it.
					for offset in [
						imath.V2f( 80, 0 ), imath.V2f( -80, 0 ),
						imath.V2f( 0, 80 ), imath.V2f( 0, -80 ),
					] :
						sampler["pixel"].setValue( centre + offset )
						self.assertAlmostEqual( sampler["color"]["a"].getValue(), 0, delta = 0.01 )

			# The prototypes are at the origin, and shouldn't be rendered.
			sampler["pixel"].setValue( imath.V2f( 320 + pixelOffset, 240 ) )
			self.assertEqual( sampler["color"]["a"].getValue(), 0 )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerPrototypeIndices( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, 0, 0 ), imath.V3f( 1, 0, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 1 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere", "./cube" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["redShader"], redColorPlug, redShaderOut = self._createConstantShader()
		redColorPlug.setValue( imath.Color3f( 1, 0, 0 ) )
		script["redShaderAssignment"] = GafferScene.ShaderAssignment()
		script["redShaderAssignment"]["in"].setInput( script["sphere"]["out"] )
		script["redShaderAssignment"]["shader"].setInput( redShaderOut )

		script["cube"] = GafferScene.Cube()

		script["greenShader"], greenColorPlug, greenShaderOut = self._createConstantShader()
		greenColorPlug.setValue( imath.Color3f( 0, 1, 0 ) )
		script["greenShaderAssignment"] = GafferScene.ShaderAssignment()
		script["greenShaderAssignment"]["in"].setInput( script["cube"]["out"] )
		script["greenShaderAssignment"]["shader"].setInput( greenShaderOut )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["redShaderAssignment"]["out"] )
		script["prototypeParent"]["children"][1].setInput( script["greenShaderAssignment"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		for position, expectedColor in [
			( imath.V2f( 186, 234 ), imath.Color4f( 1, 0, 0, 1 ) ),
			( imath.V2f( 484, 234 ), imath.Color4f( 0, 1, 0, 1 ) ),
		] :

			with self.subTest( position = position ) :

				# Assert there's an instance where we expect it.
				sampler["pixel"].setValue( position )
				self.assertEqual( sampler["color"].getValue(), expectedColor )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerInvisibleIds( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 4 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, -1, 0 ), imath.V3f( 1, -1, 0 ),
				imath.V3f( 1, 1, 0 ), imath.V3f( -1, 1, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0, 0 ] ) )
		pointInstancer.setInvisibleIDs( IECore.Int64VectorData( [ 0, 2 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["sphere"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		for ( centre, expectedAlpha ) in [
			( imath.V2f( 180, 102 ), 0 ),
			( imath.V2f( 456, 102 ), 1 ),
			( imath.V2f( 179, 379 ), 1 ),
			( imath.V2f( 456, 379 ), 0 ),
		] :

			with self.subTest( centre = centre ) :

				sampler["pixel"].setValue( centre )
				self.assertAlmostEqual( sampler["color"]["a"].getValue(), expectedAlpha )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerInvisibleIdsAndIdPrimitiveVariable( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 4 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, -1, 0 ), imath.V3f( 1, -1, 0 ),
				imath.V3f( 1, 1, 0 ), imath.V3f( -1, 1, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0, 0 ] ) )
		pointInstancer.setID( IECore.Int64VectorData( [ 3, 2, 1, 0 ] ) )
		pointInstancer.setInvisibleIDs( IECore.Int64VectorData( [ 0, 2 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["sphere"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		for ( centre, expectedAlpha ) in [
			( imath.V2f( 180, 102 ), 1 ),
			( imath.V2f( 456, 102 ), 0),
			( imath.V2f( 179, 379 ), 0 ),
			( imath.V2f( 456, 379 ), 1 ),
		] :

			with self.subTest( centre = centre ) :

				sampler["pixel"].setValue( centre )
				self.assertAlmostEqual( sampler["color"]["a"].getValue(), expectedAlpha )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerWithGroupPrototype( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0, 1, 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./group" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["transform"]["translate"]["x"].setValue( -1 )
		script["sphere"]["radius"].setValue( 0.25 )

		script["cube"] = GafferScene.Cube()
		script["cube"]["transform"]["translate"]["x"].setValue( 1 )
		script["cube"]["dimensions"].setValue( imath.V3f( 0.5 ) )

		script["group"] = GafferScene.Group()
		script["group"]["in"][0].setInput( script["sphere"]["out"] )
		script["group"]["in"][1].setInput( script["cube"]["out"] )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["group"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		for centre in [
			imath.V2f( 183, 378 ),
			imath.V2f( 462, 382 ),
		] :

			with self.subTest( centre = centre ) :

				# Assert there's an instance where we expect it.
				sampler["pixel"].setValue( centre )
				self.assertEqual( sampler["color"]["a"].getValue(), 1 )
				# And that it's not a fluke by asserting there is empty
				# space around it.
				for offset in [
					imath.V2f( 60, 0 ), imath.V2f( -60, 0 ),
					imath.V2f( 0, 60 ), imath.V2f( 0, -60 ),
				] :
					sampler["pixel"].setValue( centre + offset )
					self.assertAlmostEqual( sampler["color"]["a"].getValue(), 0, delta = 0.01 )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerMotionBlur( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )

		script["pointInstancerExpression"] = Gaffer.Expression()
		script["pointInstancerExpression"].setExpression( inspect.cleandoc(
			"""
			import IECore
			import IECoreScene

			pointInstancer = IECoreScene.PointInstancer( 1 )
			pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( ( context.getFrame() - 1 ) * 10, 0, 0 ) ] ) )
			pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )
			pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )

			parent["pointInstancer"]["object"] = pointInstancer
			"""
		) )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["sphere"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )
		script["options"]["options"]["render:deformationBlur"]["enabled"].setValue( True )
		script["options"]["options"]["render:deformationBlur"]["value"].setValue( True )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )
		script["render"]["task"].execute()

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		if self.renderer.startswith( "RenderMan" ) :
			shuffle = self.__renderManShuffle()
			shuffle["in"].setInput( reader["out"] )
			sampler["image"].setInput( shuffle["out"] )

		for x in range( 1, 638 ) :

			# Assert there's an instance where we expect it,
			# streaked horizontally across the centre of the image.
			sampler["pixel"].setValue( imath.V2f( x, 240 ) )
			self.assertGreater( sampler["color"]["a"].getValue(), 0.1 )
			# And check it's not a fluke by asserting there is empty
			# space above and below.
			for y in ( 150, 320 ) :
				sampler["pixel"].setValue( imath.V2f( x, y ) )
				self.assertEqualWithAbsError( sampler["color"]["a"].getValue(), 0, 0.006 )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerInstanceAttributes( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, 0, 0 ), imath.V3f( 1, 0, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )
		pointInstancer["myColor"] = IECoreScene.PrimitiveVariable(
			IECoreScene.PrimitiveVariable.Interpolation.Vertex,
			IECore.Color3fVectorData( [ imath.Color3f( 1, 0, 0 ), imath.Color3f( 0, 1, 0 ) ] )
		)

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["attributeReader"], attributeReaderOut = self._createColorAttributeReader( "myColor" )
		script["constantShader"], colorPlug, constantShaderOut = self._createConstantShader()
		colorPlug.setInput( attributeReaderOut )

		script["shaderAssignment"] = GafferScene.ShaderAssignment()
		script["shaderAssignment"]["in"].setInput( script["sphere"]["out"] )
		script["shaderAssignment"]["shader"].setInput( constantShaderOut )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["shaderAssignment"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		script["render"]["task"].execute()

		for centre, expectedColor in [
			[ imath.V2f( 180, 240 ), imath.Color4f( 1, 0, 0, 1 ) ],
			[ imath.V2f( 456, 240 ), imath.Color4f( 0, 1, 0, 1 ) ],
		] :

			with self.subTest( centre = centre ) :

				# Assert there's an instance where we expect it.
				sampler["pixel"].setValue( centre )
				self.assertEqual( sampler["color"].getValue(), expectedColor )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerPrototypeAttributes( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, 0, 0 ), imath.V3f( 1, 0, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 1 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere", "./sphere1" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["attributeReader"], attributeReaderOut = self._createColorAttributeReader( "user:myColor" )
		script["constantShader"], colorPlug, constantShaderOut = self._createConstantShader()
		colorPlug.setInput( attributeReaderOut )

		script["shaderAssignment"] = GafferScene.ShaderAssignment()
		script["shaderAssignment"]["in"].setInput( script["sphere"]["out"] )
		script["shaderAssignment"]["shader"].setInput( constantShaderOut )

		script["redAttributes"] = GafferScene.CustomAttributes()
		script["redAttributes"]["in"].setInput( script["shaderAssignment"]["out"] )
		script["redAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "user:myColor", imath.Color3f( 1, 0, 0 ) ) )

		script["greenAttributes"] = GafferScene.CustomAttributes()
		script["greenAttributes"]["in"].setInput( script["shaderAssignment"]["out"] )
		script["greenAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "user:myColor", imath.Color3f( 0, 1, 0 ) ) )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["redAttributes"]["out"] )
		script["prototypeParent"]["children"][1].setInput( script["greenAttributes"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		script["render"]["task"].execute()

		# Assert we picked up the colour attributes from the prototypes.
		for centre, expectedColor in [
			[ imath.V2f( 180, 240 ), imath.Color4f( 1, 0, 0, 1 ) ],
			[ imath.V2f( 456, 240 ), imath.Color4f( 0, 1, 0, 1 ) ],
		] :

			with self.subTest( centre = centre ) :
				sampler["pixel"].setValue( centre )
				self.assertEqual( sampler["color"].getValue(), expectedColor )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerIDOutputs( self ) :

		if not self.pointInstancerSupported :
			raise unittest.SkipTest( "PointInstancer not supported" )

		script = Gaffer.ScriptNode()

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition(
			IECore.V3fVectorData( [
				imath.V3f( -1, 0, 0 ), imath.V3f( 0, 0, 0 ), imath.V3f( 1, 0, 0 ),
			] )
		)
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "./sphere" ] ) )

		script["pointInstancer"] = GafferScene.ObjectToScene()
		script["pointInstancer"]["name"].setValue( "instancer" )
		script["pointInstancer"]["object"].setValue( pointInstancer )

		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setValue( 0.5 )

		script["prototypeParent"] = GafferScene.Parent()
		script["prototypeParent"]["in"].setInput( script["pointInstancer"]["out"] )
		script["prototypeParent"]["children"][0].setInput( script["sphere"]["out"] )
		script["prototypeParent"]["parent"].setValue( "/instancer" )

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 5 )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["prototypeParent"]["out"] )
		script["parent"]["children"][0].setInput( script["camera"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		idPath = self.temporaryDirectory() / "testID.exr"
		instanceIDPath = self.temporaryDirectory() / "testInstanceID.exr"

		script["outputs"] = GafferScene.Outputs()

		script["outputs"].addOutput(
			"instanceID",
			IECoreScene.Output(
				instanceIDPath.as_posix(),
				"exr",
				"float instanceID",
				{
					"layerName" : "instanceID",
					"filter" : "closest",
				},
			)
		)

		script["outputs"].addOutput(
			"id",
			IECoreScene.Output(
				idPath.as_posix(),
				"exr",
				"float id",
				{
					"layerName" : "id",
					"filter" : "closest",
				},
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		manifestPath = self.temporaryDirectory() / "manifest.exr"
		script["options"]["options"]["render:manifestFilePath"]["enabled"].setValue( True )
		script["options"]["options"]["render:manifestFilePath"]["value"].setValue( manifestPath )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		script["render"]["task"].execute()

		idReader = GafferImage.ImageReader()
		idReader["fileName"].setValue( idPath )

		instanceIDReader = GafferImage.ImageReader()
		instanceIDReader["fileName"].setValue( instanceIDPath )

		idSampler = GafferImage.ImageSampler()
		idSampler["image"].setInput( idReader["out"] )
		idSampler["channels"].setValue( IECore.StringVectorData( [ "id" ] * 4 ) )
		idSampler["interpolate"].setValue( False )

		instanceIDSampler = GafferImage.ImageSampler()
		instanceIDSampler["image"].setInput( instanceIDReader["out"] )
		instanceIDSampler["channels"].setValue( IECore.StringVectorData( [ "instanceID" ] * 4 ) )
		instanceIDSampler["interpolate"].setValue( False )

		manifest = GafferScene.RenderManifest.loadFromImageMetadata( idReader["out"].metadata(), "" )

		for pixel, expectedInstanceID in {
			imath.V2f( 184, 228 ) : 0,
			imath.V2f( 320, 228 ) : 1,
			imath.V2f( 458, 228 ) : 2,
		}.items() :

			idSampler["pixel"].setValue( pixel )
			id = idSampler["color"]["r"].getValue()

			# Reinterpret float as int.
			id = struct.pack( "f", id )
			id = struct.unpack( "I", id )[0]

			self.assertEqual( manifest.pathForID( id ), "/instancer" )

			instanceIDSampler["pixel"].setValue( pixel )
			instanceID = instanceIDSampler["color"]["r"].getValue()

			# Reinterpret float as int.
			instanceID = struct.pack( "f", instanceID )
			instanceID = struct.unpack( "I", instanceID )[0]

			self.assertEqual( instanceID, expectedInstanceID + 1 )

		# Repeat, but with custom instance IDs

		pointInstancer.setID( IECore.Int64VectorData( [ 12, 11, 10 ] ) )
		script["pointInstancer"]["object"].setValue( pointInstancer )
		script["render"]["task"].execute()
		instanceIDReader["refreshCount"].setValue( 1 )

		for pixel, expectedInstanceID in {
			imath.V2f( 184, 228 ) : 12,
			imath.V2f( 320, 228 ) : 11,
			imath.V2f( 458, 228 ) : 10,
		}.items() :

			instanceIDSampler["pixel"].setValue( pixel )
			instanceID = instanceIDSampler["color"]["r"].getValue()

			# Reinterpret float as int.
			instanceID = struct.pack( "f", instanceID )
			instanceID = struct.unpack( "I", instanceID )[0]

			self.assertEqual( instanceID, expectedInstanceID + 1 )

	def testUSDConformantOSLShaders( self ) :

		if not self.oslSurfaceSupported :
			raise unittest.SkipTest( "OSL surface shaders not supported" )

		# Render a simple constant OSL shader.

		import GafferOSL

		constant = GafferOSL.OSLShader()
		constant.loadShader( "Surface/Constant" )
		constant["parameters"]["Cs"].setValue( imath.Color3f( 1, 0.5, 0.25 ) )

		sphere = GafferScene.Sphere()

		shaderAssignment = GafferScene.ShaderAssignment()
		shaderAssignment["in"].setInput( sphere["out"] )
		shaderAssignment["shader"].setInput( constant["out"]["out"] )

		camera = GafferScene.Camera()
		camera["transform"]["translate"]["z"].setValue( 3 )

		parent = GafferScene.Parent()
		parent["in"].setInput( shaderAssignment["out"] )
		parent["children"][0].setInput( camera["out"] )

		imagePath = self.temporaryDirectory() / "test.exr"

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output( imagePath.as_posix(), "exr", "rgba", {} )
		)
		outputs["in"].setInput( parent["out"] )

		options = GafferScene.StandardOptions()
		options["options"]["render:camera"]["enabled"].setValue( True )
		options["options"]["render:camera"]["value"].setValue( "/camera" )

		rendererOptions = self._createOptions()
		rendererOptions["in"].setInput( outputs["out"] )

		render = GafferScene.Render()
		render["in"].setInput( rendererOptions["out"] )
		render["renderer"].setValue( self.renderer )
		render["task"].execute()

		# Check the result is as expected.

		imageReader = GafferImage.ImageReader()
		imageReader["fileName"].setValue( imagePath )

		self.assertEqual( self.__color4fAtUV( imageReader, imath.V2f( 0.5 ) ), imath.Color4f( 1, 0.5, 0.25, 1 ) )

		# Write the scene to USD, losing the "osl:" type
		# prefix in the process.

		sceneWriter = GafferScene.SceneWriter()
		sceneWriter["in"].setInput( parent["out"] )
		sceneWriter["fileName"].setValue( self.temporaryDirectory() / "test.usda" )

		os.environ["IECOREUSD_WRITE_CONFORMANT_OSL_SHADERS"] = "1"
		sceneWriter["task"].execute()

		# Render using the USD.

		sceneReader = GafferScene.SceneReader()
		sceneReader["fileName"].setInput( sceneWriter["fileName"] )

		outputs["in"].setInput( sceneReader["out"] )
		# Make sure the shader is on the path. The wrapper would have done
		# this for us if IECOREUSD_WRITE_CONFORMANT_OSL_SHADERS was set at
		# the time it ran.
		os.environ["OSL_SHADER_PATHS"] = "{}{}{}".format(
			os.environ["OSL_SHADER_PATHS"], os.pathsep, Gaffer.rootPath() / "shaders" / "Surface"
		)

		render["task"].execute()

		# Check we still managed to find the right shader.

		imageReader["refreshCount"].setValue( 1 )
		self.assertEqual( self.__color4fAtUV( imageReader, imath.V2f( 0.5 ) ), imath.Color4f( 1, 0.5, 0.25, 1 ) )

	def testLegacyOSLShaders( self ) :

		if not self.oslSurfaceSupported :
			raise unittest.SkipTest( "OSL surface shaders not supported" )

		# Render a simple constant OSL shader.

		sceneReader = GafferScene.SceneReader()

		imagePath = self.temporaryDirectory() / "test.exr"

		outputs = GafferScene.Outputs()
		outputs.addOutput(
			"beauty",
			IECoreScene.Output( imagePath.as_posix(), "exr", "rgba", {} )
		)
		outputs["in"].setInput( sceneReader["out"] )

		rendererOptions = self._createOptions()
		rendererOptions["in"].setInput( outputs["out"] )

		render = GafferScene.Render()
		render["in"].setInput( rendererOptions["out"] )
		render["renderer"].setValue( self.renderer )

		imageReader = GafferImage.ImageReader()
		imageReader["fileName"].setValue( imagePath )

		for fileName in [
			pathlib.Path( __file__ ).parent / "sccFiles" / "oldShaders.scc",
			pathlib.Path( __file__ ).parent / "usdFiles" / "oldShaders.usda",
			pathlib.Path( __file__ ).parent / "usdFiles" / "oldShadersConformant.usda"
		]:
			with self.subTest( file = fileName.name ):
				sceneReader["fileName"].setValue( fileName )
				render["task"].execute()

				# Check the result is as expected.

				imageReader["refreshCount"].setValue( imageReader["refreshCount"].getValue() + 1 )

				self.assertTrue( imath.Color3f( *list( self.__color4fAtUV( imageReader, imath.V2f( 0.25, 0.25 ) ) )[:3] ).equalWithAbsError( imath.Color3f( 0.75, 2/3, 0.25 ), 0.000001 ) )
				self.assertTrue( imath.Color3f( *list( self.__color4fAtUV( imageReader, imath.V2f( 0.25, 0.75 ) ) )[:3] ).equalWithAbsError( imath.Color3f( 0.1, 0.2, 0.3 ), 0.000001 ) )
				self.assertTrue( imath.Color3f( *list( self.__color4fAtUV( imageReader, imath.V2f( 0.75, 0.25 ) ) )[:3] ).equalWithAbsError( imath.Color3f( 0.2, 0.4, 0.6 ), 0.000001 ) )
				self.assertTrue( imath.Color3f( *list( self.__color4fAtUV( imageReader, imath.V2f( 0.75, 0.75 ) ) )[:3] ).equalWithAbsError( imath.Color3f( 0.75, 0.25, 0.25 ), 0.000001 ) )

	def testUSDMeshLight( self ) :

		script = Gaffer.ScriptNode()

		script["camera"] = GafferScene.Camera()
		script["camera"]["transform"]["translate"]["z"].setValue( 2.207)
		script["camera"]["fieldOfView"].setValue( 45.0 )

		script["diffuseShader"], diffuseShaderColorPlug, diffuseShaderOut = self._createDiffuseShader()

		script["diffusePlane"] = GafferScene.Plane()
		# Make the geometry different so Cycles shader assignments work correctly.
		script["diffusePlane"]["divisions"].setValue( imath.V2i( 2, 2 ) )

		script["diffuseAssignment"] = GafferScene.ShaderAssignment()
		script["diffuseAssignment"]["in"].setInput( script["diffusePlane"]["out"] )
		script["diffuseAssignment"]["shader"].setInput( diffuseShaderOut )

		script["meshLightPlane"] = GafferScene.Plane()
		script["meshLightPlane"]["transform"]["translate"].setValue( imath.V3f( 0.5, 0, 0.5 ) )
		script["meshLightPlane"]["transform"]["rotate"].setValue( imath.V3f( 0.0, -90.0, 0.0 ) )

		script["emissiveShader"], emissiveShaderColorPlug, emissiveShaderOut = self._createEmissiveShader()

		# The best supported solid color shader across all renderers looks to be a checkerboard
		# with both colors set to the same value.
		script["emissiveChecker"], emissiveCheckerColor1, emissiveCheckerColor2, emissiveCheckerOut = self._createCheckerShader()
		emissiveCheckerColor1.setValue( imath.Color3f( 1.0, 1.0, 0.0 ) )
		emissiveCheckerColor2.setValue( imath.Color3f( 1.0, 1.0, 0.0 ) )

		script["lightSurfaceAssignment"] = GafferScene.ShaderAssignment()
		script["lightSurfaceAssignment"]["in"].setInput( script["meshLightPlane"]["out"] )
		script["lightSurfaceAssignment"]["shader"].setInput( emissiveShaderOut )

		script["meshLight"] = GafferScene.CustomAttributes()
		script["meshLight"]["in"].setInput( script["lightSurfaceAssignment"]["out"] )
		# To avoid adding a module dependency on `GafferUSD`, we add attributes
		# equivalent to what USDMeshLight would add.
		def setMeshLightAttributes( color ) :
			script["meshLight"]["extraAttributes"].setValue(
				IECore.CompoundObject( {
					"light" : IECoreScene.ShaderNetwork(
						shaders = {
							"__shader" : IECoreScene.Shader(
								"MeshLight", "light",
								{ "color" : IECore.Color3fData( color ), "intensity" : 1000.0 },
							)
						},
						output = "__shader",
					),
				} )
			)
		setMeshLightAttributes( imath.Color3f( 1.0 ) )

		script["planeFilter"] = GafferScene.PathFilter()
		script["planeFilter"]["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )

		script["lightSets"] = GafferScene.Set()
		script["lightSets"]["in"].setInput( script["meshLight"]["out"] )
		script["lightSets"]["filter"].setInput( script["planeFilter"]["out"] )
		script["lightSets"]["name"].setValue( "__lights defaultLights" )

		script["parent"] = GafferScene.Parent()
		script["parent"]["in"].setInput( script["camera"]["out"] )
		script["parent"]["children"][0].setInput( script["diffuseAssignment"]["out"] )
		script["parent"]["children"][1].setInput( script["lightSets"]["out"] )
		script["parent"]["parent"].setValue( "/" )

		imagePath = self.temporaryDirectory() / "test.exr"

		script["outputs"] = GafferScene.Outputs()
		script["outputs"].addOutput(
			"beauty",
			IECoreScene.Output(
				imagePath.as_posix(),
				"exr",
				"rgba"
			)
		)

		script["outputs"]["in"].setInput( script["parent"]["out"] )

		script["options"] = GafferScene.StandardOptions()
		script["options"]["in"].setInput( script["outputs"]["out"] )
		script["options"]["options"]["render:camera"]["enabled"].setValue( True )
		script["options"]["options"]["render:camera"]["value"].setValue( "/camera" )

		script["rendererOptions"] = self._createOptions()
		script["rendererOptions"]["in"].setInput( script["options"]["out"] )

		script["render"] = GafferScene.Render()
		script["render"]["in"].setInput( script["rendererOptions"]["out"] )
		script["render"]["renderer"].setValue( self.renderer )

		reader = GafferImage.ImageReader()
		reader["fileName"].setValue( imagePath )

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( reader["out"] )

		for emissiveColor in [ emissiveCheckerOut, imath.Color3f( 0.0 ), imath.Color3f( 1.0, 0.0, 1.0 ), imath.Color3f( 1.0 ) ] :
			for lightColor in [ imath.Color3f( 0.0 ), imath.Color3f( 0.0, 1.0, 1.0 ), imath.Color3f( 1.0 ) ] :
				if isinstance( emissiveColor, imath.Color3f ) :
					emissiveShaderColorPlug.setInput( None )
					emissiveShaderColorPlug.setValue( emissiveColor )
				else :
					emissiveShaderColorPlug.setValue( imath.Color3f( 0.0 ) )
					emissiveShaderColorPlug.setInput( emissiveCheckerOut )

				setMeshLightAttributes( lightColor )

				script["render"]["task"].execute()
				reader["refreshCount"].setValue( reader["refreshCount"].getValue() + 1 )

				with self.subTest( emissiveColor = emissiveColor, lightColor = lightColor ) :

					sampler["pixel"].setValue( imath.V2f( 600, 240 ) )
					emissivePixelColor = sampler["color"].getValue()

					sampler["pixel"].setValue( imath.V2f( 320, 240 ) )

					planePixelColor = sampler["color"].getValue()
					emissiveColor = emissiveColor if isinstance( emissiveColor, imath.Color3f ) else emissiveCheckerColor1.getValue()
					targetColor = emissiveColor * lightColor

					for i in range( 0, 3 ) :
						with self.subTest( i = i ) :
							# The surface color (emissive) is not modified.
							self.assertAlmostEqual( emissivePixelColor[i], emissiveColor[i] )

							if targetColor[i] > 0.0 :
								# Renderers are not totally consistent about light contribution from
								# the emissive surface shader. If the target color channel is non-zero
								# we should have a strong presence of that channel on the diffuse plane.
								self.assertGreater( planePixelColor[i], 0.5 )
							else :
								# We also allow for some emission coming from the surface shader on
								# the diffuse plane.
								self.assertLess( planePixelColor[i], 0.1 )

	## Should be implemented by derived classes to return
	# an appropriate Shader node with a constant surface shader loaded, along
	# with the plug for the colour parameter and the output plug to be connected
	# to a ShaderAssignment.
	def _createConstantShader( self ) :

		raise NotImplementedError

	## Should be implemented by derived classes to return
	# an appropriate Shader node with a diffuse surface shader loaded, along
	# with the plug for the colour parameter and the output plug to be connected
	# to a ShaderAssignment.
	def _createDiffuseShader( self ) :

		raise NotImplementedError

	## Should be implemented by derived classes to return
	# an appropriate Shader node with an emissive surface shader loaded, along
	# with the plug for the colour parameter and the output plug to be connected
	# to a ShaderAssignment.
	def _createEmissiveShader( self ) :

		return NotImplementedError

	# Should be implemented by derived classes to return an appropriate Light
	# node with a distant light loaded, along with the plug for the colour
	# parameter.
	def _createDistantLight( self ) :

		raise NotImplementedError

	# Should be implemented by derived classes to return a Shader node
	# which will read the requested attribute, along with the output plug
	# from that node.
	def _createColorAttributeReader( self, attributeName ) :

		raise NotImplementedError

	## Should be implemented by derived classes to return
	# the name of a bool attribute which controls camera visibility.
	def _cameraVisibilityAttribute( self ) :

		raise NotImplementedError

	## May be implemented by derived classes to return
	# an Options node to control rendering.
	def _createOptions( self ) :

		return GafferScene.CustomOptions()

	## Should be implemented by derived classes to return
	# an appropriate Shader node with a checkerboard texture loaded, along
	# with the plug for the first colour parameter, the plug for the second
	# colour parameter and the output plug to be connected to a shader color
	# plug.
	def _createCheckerShader( self ) :

		raise NotImplementedError

	def __renderManShuffle( self ) :

		## \todo This workaround has been added to avoid failures in CI.
		# Bafflingly, what seems to be happening is that after a certain
		# number of renders, RenderMan's EXR driver generates bogus channel
		# names for a single render and then recovers. For CI to pass, we
		# resort to looking for either set of channel names. We've reported
		# this upstream, so hopefully we can revert to the standard channel
		# names one day.
		shuffle = GafferImage.Shuffle()
		shuffle["missingSourceMode"].setValue( shuffle.MissingSourceMode.Ignore )

		for src, dst in [
			( "Ci.R", "R" ),
			( "Ci.G", "G" ),
			( "Ci.B", "B" ),
		] :
			shufflePlug = Gaffer.ShufflePlug( f"shuffle{dst}" )
			shufflePlug["source"].setValue( src )
			shufflePlug["destination"].setValue( dst )
			shufflePlug["deleteSource"].setValue( True )
			shufflePlug["replaceDestination"].setValue( False )

			shuffle["shuffles"].addChild( shufflePlug )

		return shuffle

	def __color4fAtUV( self, image, uv ) :

		sampler = GafferImage.ImageSampler()
		sampler["image"].setInput( image["out"] )
		dw = image['out']["format"].getValue().getDisplayWindow().size()
		sampler["pixel"].setValue( uv * imath.V2f( dw.x, dw.y ) )
		return sampler["color"].getValue()
