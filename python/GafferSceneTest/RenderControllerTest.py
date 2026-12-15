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

import inspect
import unittest

import imath

import IECore
import IECoreScene

import Gaffer
import GafferTest
import GafferScene
import GafferSceneTest

class RenderControllerTest( GafferSceneTest.SceneTestCase ) :

	def testConstructorAndAccessors( self ) :

		sphere = GafferScene.Sphere()
		context1 = Gaffer.Context()
		renderer = GafferScene.Private.IECoreScenePreview.Renderer.create(
			"OpenGL",
			GafferScene.Private.IECoreScenePreview.Renderer.RenderType.Interactive
		)
		controller = GafferScene.RenderController( sphere["out"], context1, renderer )

		self.assertTrue( controller.renderer().isSame( renderer ) )
		self.assertTrue( controller.getScene().isSame( sphere["out"] ) )
		self.assertTrue( controller.getContext().isSame( context1 ) )

		cube = GafferScene.Cube()
		context2 = Gaffer.Context()

		controller.setScene( cube["out"] )
		controller.setContext( context2 )

		self.assertTrue( controller.getScene().isSame( cube["out"] ) )
		self.assertTrue( controller.getContext().isSame( context2 ) )

	def testBoundUpdate( self ) :

		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.Renderer.create(
			"OpenGL",
			GafferScene.Private.IECoreScenePreview.Renderer.RenderType.Interactive
		)
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.update()
		self.assertEqual(
			renderer.command( "gl:queryBound", {} ),
			group["out"].bound( "/" )
		)

		sphere["transform"]["translate"]["x"].setValue( 1 )
		controller.update()
		self.assertEqual(
			renderer.command( "gl:queryBound", {} ),
			group["out"].bound( "/" )
		)

	def testUpdateMatchingPaths( self ) :

		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( sphere["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.Renderer.create(
			"OpenGL",
			GafferScene.Private.IECoreScenePreview.Renderer.RenderType.Interactive
		)
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 3 )
		controller.update()

		def bound( path ) :

			renderer.option( "gl:selection", IECore.PathMatcherData( IECore.PathMatcher( [ path ] ) ) )
			return renderer.command( "gl:queryBound", { "selection" : True } )

		boundOrig = sphere["out"].bound( "/sphere" )
		self.assertEqual( bound( "/group/sphere" ), boundOrig )
		self.assertEqual( bound( "/group/sphere1" ), boundOrig )

		sphere["radius"].setValue( 2 )

		self.assertEqual( bound( "/group/sphere" ), boundOrig )
		self.assertEqual( bound( "/group/sphere1" ), boundOrig )

		controller.updateMatchingPaths( IECore.PathMatcher( [ "/group/sphere" ] ) )

		boundUpdated = sphere["out"].bound( "/sphere" )
		self.assertEqual( bound( "/group/sphere" ), boundUpdated )
		self.assertEqual( bound( "/group/sphere1" ), boundOrig )

		controller.update()

		self.assertEqual( bound( "/group/sphere" ), boundUpdated )
		self.assertEqual( bound( "/group/sphere1" ), boundUpdated )

	def testUpdateMatchingPathsAndInheritedTransforms( self ) :

		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( sphere["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.Renderer.create(
			"OpenGL",
			GafferScene.Private.IECoreScenePreview.Renderer.RenderType.Interactive
		)
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 3 )
		controller.update()

		def bound( path ) :

			renderer.option( "gl:selection", IECore.PathMatcherData( IECore.PathMatcher( [ path ] ) ) )
			return renderer.command( "gl:queryBound", { "selection" : True } )

		untranslatedBound = group["out"].bound( "/group/sphere" ) * group["out"].fullTransform( "/group/sphere" )
		self.assertEqual( bound( "/group/sphere" ), untranslatedBound )
		self.assertEqual( bound( "/group/sphere1" ), untranslatedBound )

		group["transform"]["translate"]["x"].setValue( 2 )
		translatedBound = group["out"].bound( "/group/sphere" ) * group["out"].fullTransform( "/group/sphere" )

		controller.updateMatchingPaths( IECore.PathMatcher( [ "/group/sphere" ] ) )

		self.assertEqual( bound( "/group/sphere" ), translatedBound )
		self.assertEqual( bound( "/group/sphere1" ), untranslatedBound )

		controller.update()

		self.assertEqual( bound( "/group/sphere" ), translatedBound )
		self.assertEqual( bound( "/group/sphere1" ), translatedBound )

	def testUpdateRemoveFromLightSet( self ) :

		sphere = GafferScene.Sphere()
		lightSet = GafferScene.Set()
		lightSet["in"].setInput( sphere["out"] )
		lightSet["name"].setValue( '__lights' )
		lightSet["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

		renderer = GafferScene.Private.IECoreScenePreview.Renderer.create(
			"OpenGL",
			GafferScene.Private.IECoreScenePreview.Renderer.RenderType.Interactive
		)
		controller = GafferScene.RenderController( sphere["out"], Gaffer.Context(), renderer )
		controller.update()
		self.assertEqual(
			renderer.command( "gl:queryBound", {} ),
			lightSet["out"].bound( "/" )
		)

		controller.setScene( lightSet["out"] )
		controller.update()
		self.assertEqual(
			renderer.command( "gl:queryBound", {} ),
			lightSet["out"].bound( "/" )
		)

		# While doing this exact same thing worked the first time, there was a bug where
		# rendering geo that had previously been rendered in the lights pass would fail.
		controller.setScene( sphere["out"] )
		controller.update()
		self.assertEqual(
			renderer.command( "gl:queryBound", {} ),
			lightSet["out"].bound( "/" )
		)

	def testLightLinks( self ) :

		sphere = GafferScene.Sphere()

		attributes = GafferScene.StandardAttributes()
		attributes["in"].setInput( sphere["out"] )
		attributes["attributes"]["linkedLights"]["enabled"].setValue( True )
		attributes["attributes"]["linkedLights"]["value"].setValue( "defaultLights" )
		attributes["attributes"]["doubleSided"]["enabled"].setValue( True )
		attributes["attributes"]["doubleSided"]["value"].setValue( False )

		lightA = GafferSceneTest.TestLight()
		lightA.loadShader( "simpleLight" )
		lightA["name"].setValue( "lightA" )
		lightA["sets"].setValue( "A" )

		lightB = GafferSceneTest.TestLight()
		lightB.loadShader( "simpleLight" )
		lightB["name"].setValue( "lightB" )
		lightB["sets"].setValue( "B" )

		group = GafferScene.Group()
		group["in"][0].setInput( attributes["out"] )
		group["in"][1].setInput( lightA["out"] )
		group["in"][2].setInput( lightB["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

		capturedSphere = renderer.capturedObject( "/group/sphere" )
		capturedLightA = renderer.capturedObject( "/group/lightA" )
		capturedLightB = renderer.capturedObject( "/group/lightB" )

		# Since the linking expression is "defaultLights" and there are
		# no non-default lights, we don't expect to have light links.

		self.assertEqual( capturedSphere.capturedLinks( "lights" ), None )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 1 )

		# If we restrict to just one set of lights, then we expect an
		# edit to update the links.

		attributes["attributes"]["linkedLights"]["value"].setValue( "A" )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), { capturedLightA } )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 2 )

		# Likewise if we restrict to the other set of lights.

		attributes["attributes"]["linkedLights"]["value"].setValue( "B" )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), { capturedLightB } )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 3 )

		# Likewise if we add exclusions.

		attributes["attributes"]["linkedLights:exclusions"]["enabled"].setValue( True )
		attributes["attributes"]["linkedLights:exclusions"]["value"].setValue( "B" )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), set() )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 4 )

		# Or update exclusions.

		attributes["attributes"]["linkedLights:exclusions"]["value"].setValue( "A" )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), { capturedLightB } )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 5 )

		attributes["attributes"]["linkedLights:exclusions"]["value"].setValue( " " )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), { capturedLightB } )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 6 )

		# If we change an attribute which has no bearing on light linking,
		# we don't want links to be emitted again. Attributes change frequently
		# and light linking can be expensive.

		attributes["attributes"]["doubleSided"]["value"].setValue( True )
		controller.update()
		self.assertEqual( capturedSphere.capturedLinks( "lights" ), { capturedLightB } )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 6 )

		del capturedSphere, capturedLightA, capturedLightB

	@GafferTest.TestRunner.PerformanceTestMethod()
	def testLightLinkPerformance( self ) :

		numSpheres = 10000
		numLights = 1000

		# Make a bunch of spheres

		sphere = GafferScene.Sphere()

		spherePlane = GafferScene.Plane()
		spherePlane["name"].setValue( "spheres" )
		spherePlane["divisions"].setValue( imath.V2i( 1, numSpheres / 2 - 1 ) )

		sphereInstancer = GafferScene.Instancer()
		sphereInstancer["in"].setInput( spherePlane["out"] )
		sphereInstancer["prototypes"].setInput( sphere["out"] )
		sphereInstancer["parent"].setValue( "/spheres" )

		# Make a bunch of lights

		light = GafferSceneTest.TestLight()
		light.loadShader( "simpleLight" )

		lightPlane = GafferScene.Plane()
		lightPlane["name"].setValue( "lights" )
		lightPlane["divisions"].setValue( imath.V2i( 1, numLights / 2 - 1 ) )

		lightInstancer = GafferScene.Instancer()
		lightInstancer["in"].setInput( lightPlane["out"] )
		lightInstancer["prototypes"].setInput( light["out"] )
		lightInstancer["parent"].setValue( "/lights" )

		# Make a single non-default light. This
		# will trigger linking of all the others.

		nonDefaultLight = GafferSceneTest.TestLight()
		nonDefaultLight.loadShader( "simpleLight" )
		nonDefaultLight["defaultLight"].setValue( False )

		# Group everything into one scene

		group = GafferScene.Group()
		group["in"][0].setInput( sphereInstancer["out"] )
		group["in"][1].setInput( lightInstancer["out"] )
		group["in"][2].setInput( nonDefaultLight["out"] )

		# See how quickly we can output those links

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )

		with GafferTest.TestRunner.PerformanceScope() :
			controller.update()

		# Sanity check that we did output links as expected.

		links = renderer.capturedObject( "/group/spheres/instances/sphere/0" ).capturedLinks( "lights" )
		self.assertEqual( len( links ), numLights )

	def linkingPerformanceTest( self, lightInclusions = None, lightExclusions = None, shadowInclusions = None, shadowExclusions = None, timeUpdate = False ) :

		numSpheres = 10000
		numLights = 1000

		# Make a bunch of spheres

		sphere = GafferScene.Sphere()

		spherePlane = GafferScene.Plane()
		spherePlane["name"].setValue( "spheres" )
		spherePlane["divisions"].setValue( imath.V2i( 1, numSpheres / 2 - 1 ) )

		sphereInstancer = GafferScene.Instancer()
		sphereInstancer["in"].setInput( spherePlane["out"] )
		sphereInstancer["prototypes"].setInput( sphere["out"] )
		sphereInstancer["parent"].setValue( "/spheres" )

		# Make a bunch of lights

		light = GafferSceneTest.TestLight()
		light.loadShader( "simpleLight" )

		lightPlane = GafferScene.Plane()
		lightPlane["name"].setValue( "lights" )
		lightPlane["divisions"].setValue( imath.V2i( 1, numLights / 2 - 1 ) )

		lightInstancer = GafferScene.Instancer()
		lightInstancer["in"].setInput( lightPlane["out"] )
		lightInstancer["prototypes"].setInput( light["out"] )
		lightInstancer["parent"].setValue( "/lights" )

		group = GafferScene.Group()
		group["in"][0].setInput( sphereInstancer["out"] )
		group["in"][1].setInput( lightInstancer["out"] )

		groupFilter = GafferScene.PathFilter()
		groupFilter["paths"].setValue( IECore.StringVectorData( [ "/group" ] ) )

		attributes = GafferScene.StandardAttributes()
		attributes["in"].setInput( group["out"] )
		attributes["filter"].setInput( groupFilter["out"] )

		attributes["attributes"]["linkedLights"]["enabled"].setValue( lightInclusions is not None )
		attributes["attributes"]["linkedLights"]["value"].setValue( lightInclusions or "" )
		attributes["attributes"]["linkedLights:exclusions"]["enabled"].setValue( lightExclusions is not None )
		attributes["attributes"]["linkedLights:exclusions"]["value"].setValue( lightExclusions or "" )

		attributes["attributes"]["shadowedLights"]["enabled"].setValue( shadowInclusions is not None )
		attributes["attributes"]["shadowedLights"]["value"].setValue( shadowInclusions or "" )
		attributes["attributes"]["shadowedLights:exclusions"]["enabled"].setValue( shadowExclusions is not None )
		attributes["attributes"]["shadowedLights:exclusions"]["value"].setValue( shadowExclusions or "" )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( attributes["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )

		# See how quickly we can output those links

		if not timeUpdate :
			with GafferTest.TestRunner.PerformanceScope() :
				controller.update()
		else :
			controller.update()

		# Sanity check that we did output links as expected.

		capturedSphere = renderer.capturedObject( "/group/spheres/instances/sphere/0" )
		self.assertEqual( len( capturedSphere.capturedLinks( "lights" ) ), numLights - 1 )
		if shadowInclusions is not None :
			self.assertEqual( len( capturedSphere.capturedLinks( "shadowedLights" ) ), numLights - 1 )
		else :
			self.assertIsNone( capturedSphere.capturedLinks( "shadowedLights" ) )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 1 )
		self.assertEqual( capturedSphere.numLinkEdits( "shadowedLights" ), 1 )

		# Update an unrelated attribute and check that no additional linking was performed.

		attributes["attributes"]["doubleSided"]["enabled"].setValue( True )

		if timeUpdate :
			with GafferTest.TestRunner.PerformanceScope() :
				controller.update()
		else :
			controller.update()

		self.assertEqual( len( capturedSphere.capturedLinks( "lights" ) ), numLights - 1 )
		self.assertEqual( capturedSphere.numLinkEdits( "lights" ), 1 )
		self.assertEqual( capturedSphere.numLinkEdits( "shadowedLights" ), 1 )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightLinkOnlyInclusionsPerformance( self ) :

		self.linkingPerformanceTest( "defaultLights - /group/lights/instances/light/0" )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightLinkOnlyInclusionsUpdatePerformance( self ) :

		self.linkingPerformanceTest( "defaultLights - /group/lights/instances/light/0", timeUpdate = True )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightLinkExclusionsPerformance( self ) :

		self.linkingPerformanceTest( "defaultLights", "/group/lights/instances/light/0" )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightLinkExclusionsUpdatePerformance( self ) :

		self.linkingPerformanceTest( "defaultLights", "/group/lights/instances/light/0", timeUpdate = True )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightAndShadowLinkOnlyInclusionsPerformance( self ) :

		self.linkingPerformanceTest( "defaultLights - /group/lights/instances/light/0", shadowInclusions = "__lights - /group/lights/instances/light/1" )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightAndShadowLinkOnlyInclusionsUpdatePerformance( self ) :

		self.linkingPerformanceTest( "defaultLights - /group/lights/instances/light/0", shadowInclusions = "__lights - /group/lights/instances/light/1", timeUpdate = True )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightAndShadowLinkExclusionsPerformance( self ) :

		self.linkingPerformanceTest( "defaultLights", "/group/lights/instances/light/0", "__lights", "/group/lights/instances/light/1" )

	@GafferTest.TestRunner.PerformanceTestMethod( repeat = 5 )
	def testLightAndShadowLinkExclusionsUpdatePerformance( self ) :

		self.linkingPerformanceTest( "defaultLights", "/group/lights/instances/light/0", "__lights", "/group/lights/instances/light/1", timeUpdate = True )

	def testDeformingLight( self ) :

		# Make a deforming mesh light by hand.

		frame = GafferTest.FrameNode()

		sphere = GafferScene.Sphere()
		sphere["radius"].setInput( frame["output"] )
		sphere["type"].setValue( sphere.Type.Primitive )

		lightSet = GafferScene.Set()
		lightSet["in"].setInput( sphere["out"] )
		lightSet["name"].setValue( '__lights' )
		lightSet["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

		# Turn on deformation blur.

		options = GafferScene.StandardOptions()
		options["in"].setInput( lightSet["out"] )
		options["options"]["render:deformationBlur"]["enabled"].setValue( True )
		options["options"]["render:deformationBlur"]["value"].setValue( True )

		# Render, and check we get the samples we want.

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( options["out"], Gaffer.Context(), renderer )
		controller.update()

		self.assertEqual( [ s.radius() for s in renderer.capturedObject( "/sphere" ).capturedSamples() ], [ 0.75, 1.25 ] )
		self.assertEqual( renderer.capturedObject( "/sphere" ).capturedSampleTimes(), [ 0.75, 1.25 ] )

	def testDeletingObject( self ) :

		sphere = GafferScene.Sphere()

		sphereFilter = GafferScene.PathFilter()
		sphereFilter["paths"].setValue( IECore.StringVectorData( [ "/sphere" ] ) )

		deleteObject = GafferScene.DeleteObject()
		deleteObject["in"].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( deleteObject["out"], Gaffer.Context(), renderer )
		controller.update()
		self.assertIsNotNone( renderer.capturedObject( "/sphere" ) )

		deleteObject["filter"].setInput( sphereFilter["out"] )
		controller.update()
		self.assertIsNone( renderer.capturedObject( "/sphere" ) )

	@GafferTest.TestRunner.PerformanceTestMethod()
	def testCapsuleDeformPerformance( self ) :

		# Test the performance of doing an edit to one thing in a scene which contains many Capsules
		# with deformation blur turned on. This stresses our mechanism for determining that the Capsules
		# haven't changed.

		sphere = GafferScene.Sphere()

		sphereFilter = GafferScene.PathFilter()
		sphereFilter["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

		encapsulate = GafferScene.Encapsulate()
		encapsulate["in"].setInput( sphere["out"] )
		encapsulate["filter"].setInput( sphereFilter["out"] )

		duplicate = GafferScene.Duplicate()
		duplicate["in"].setInput( encapsulate["out"] )
		duplicate["filter"].setInput( sphereFilter["out"] )
		duplicate["copies"].setValue( 50000 )
		duplicate["transform"]["translate"].setValue( imath.V3f( 1.5, 0, 0 ) )
		duplicate["transform"]["rotate"].setValue( imath.V3f( 0.03, 2.4, 0.8 ) )

		editedSphere = GafferScene.Sphere()
		editedSphere["radius"].setValue( 8 )

		group = GafferScene.Group()
		group["in"][0].setInput( duplicate["out"] )
		group["in"][1].setInput( editedSphere["out"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( group["out"] )
		standardOptions["options"]["render:deformationBlur"]["value"].setValue( True )
		standardOptions["options"]["render:deformationBlur"]["enabled"].setValue( True )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )

		controller.update()

		# Modify a simple object not related to the capsule - this shouldn't trigger a regenerate
		editedSphere["divisions"].setValue( imath.V2i( 6 ) )

		with GafferTest.TestRunner.PerformanceScope() :
			controller.update()

	def testCapsuleNoBogusRegenerate( self ) :

		sphere = GafferScene.Sphere()

		sphereFilter = GafferScene.PathFilter()
		sphereFilter["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

		encapsulate = GafferScene.Encapsulate()
		encapsulate["in"].setInput( sphere["out"] )
		encapsulate["filter"].setInput( sphereFilter["out"] )

		editedSphere = GafferScene.Sphere()
		editedSphere["name"].setValue( "editedSphere" )
		editedSphere["radius"].setValue( 8 )

		group = GafferScene.Group()
		group["in"][0].setInput( encapsulate["out"] )
		group["in"][1].setInput( editedSphere["out"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( group["out"] )
		standardOptions["options"]["render:deformationBlur"]["value"].setValue( True )
		standardOptions["options"]["render:deformationBlur"]["enabled"].setValue( True )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )

		controller.update()

		original = renderer.capturedObject( "/group/sphere" )

		editedSphere["divisions"].setValue( imath.V2i( 6 ) )
		controller.update()

		# Editing the sphere shouldn't cause the capsule to be regenerated
		self.assertTrue( renderer.capturedObject( "/group/sphere" ).isSame( original ) )

	@unittest.expectedFailure
	def testCapsuleModifyOnFrameNotShutter( self ) :

		# Test a weird corner case where none of the shutter samples contributing to a Capsule have changed,
		# but the capsule actually has changed - because it is sampled on frame, and the on-frame data is
		# different even though none of the shutter samples have changed.
		#
		# This is currently an expected failure because we consider it worthwhile to use the same mechanism
		# as other objects for caching things that don't support deformation blur - even though a Capsule
		# doesn't support deformation blur, we still consider it to have not changed if the hashes of the
		# deformation samples haven't changed. It introduces a minor inconsistency, but no other solution
		# offers the same level of performance for Capsules that haven't changed without introducing more
		# complex code

		rootFilter = GafferScene.PathFilter()
		rootFilter["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

		sphere = GafferScene.Sphere()

		sphereEncapsulate = GafferScene.Encapsulate()
		sphereEncapsulate["in"].setInput( sphere["out"] )
		sphereEncapsulate["filter"].setInput( rootFilter["out"] )

		cube = GafferScene.Cube()
		cube["name"].setValue( "sphere" )

		cubeEncapsulate = GafferScene.Encapsulate()
		cubeEncapsulate["in"].setInput( cube["out"] )
		cubeEncapsulate["filter"].setInput( rootFilter["out"] )

		switch = Gaffer.Switch()
		switch.setup( sphereEncapsulate["out"] )
		switch["in"][0].setInput( sphereEncapsulate["out"] )
		switch["in"][1].setInput( cubeEncapsulate["out"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( switch["out"] )
		standardOptions["options"]["render:deformationBlur"]["value"].setValue( True )
		standardOptions["options"]["render:deformationBlur"]["enabled"].setValue( True )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )

		controller.update()
		self.assertEqual( renderer.capturedObject( "/sphere" ).capturedSamples()[0].scene(), sphere["out"] )

		# We now modify the capsule on frame 1, but crucially, NOT at time 0.75 or 1.25, which are
		# the times that get sampled by the shutter. This tests a corner case where a capsule is incorrectly
		# cached ( because it wouldn't have changed if it was a usual object that is sampled by the shutter )

		switch["expression"] = Gaffer.Expression()
		switch["expression"].setExpression( 'parent["index"] = context.getFrame() == 1.0', "python" )

		controller.update()
		self.assertEqual( renderer.capturedObject( "/sphere" ).capturedSamples()[0].scene(), cube["out"] )

	def testHideLinkedLight( self ) :

		# One default light and one non-default light, which will
		# result in light links being emitted to the renderer.

		defaultLight = GafferSceneTest.TestLight()
		defaultLight.loadShader( "simpleLight" )
		defaultLight["name"].setValue( "defaultLight" )
		defaultLightAttributes = GafferScene.StandardAttributes()
		defaultLightAttributes["in"].setInput( defaultLight["out"] )

		nonDefaultLight = GafferSceneTest.TestLight()
		nonDefaultLight.loadShader( "simpleLight" )
		nonDefaultLight["name"].setValue( "nonDefaultLight" )
		nonDefaultLight["defaultLight"].setValue( False )

		plane = GafferScene.Plane()

		group = GafferScene.Group()
		group["in"][0].setInput( defaultLightAttributes["out"] )
		group["in"][1].setInput( nonDefaultLight["out"] )
		group["in"][2].setInput( plane["out"] )

		# Output a scene. Only the default light should be linked.

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

		capturedPlane = renderer.capturedObject( "/group/plane" )

		self.assertEqual( capturedPlane.capturedLinks( "lights" ), { renderer.capturedObject( "/group/defaultLight" ) } )

		# Hide the default light. It should be removed from the render,
		# and the plane should be linked to an empty light set.

		defaultLightAttributes["attributes"]["scene:visible"]["enabled"].setValue( True )
		defaultLightAttributes["attributes"]["scene:visible"]["value"].setValue( False )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/defaultLight" ) )
		self.assertEqual( capturedPlane.capturedLinks( "lights" ), set() )

	def testAttributeDirtyPropagation( self ) :

		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		options = GafferScene.StandardOptions()

		sphereSet = GafferScene.Set()
		sphereSet["name"].setValue( "render:spheres" )
		setFilter = GafferScene.PathFilter()
		setFilter["paths"].setValue( IECore.StringVectorData( [ "/group/sphere" ] ) )
		sphereSet["filter"].setInput( setFilter["out"] )

		group["in"][0].setInput( sphere["out"] )
		options["in"].setInput( group["out"] )
		sphereSet["in"].setInput( options["out"] )

		globalAttr = GafferScene.CustomAttributes()
		globalAttrPlug = Gaffer.NameValuePlug( "user:globalAttr", IECore.IntData( 0 ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		globalAttr["attributes"].addChild( globalAttrPlug )
		globalAttr["global"].setValue( True )

		groupAttr = GafferScene.CustomAttributes()
		groupAttrPlug = Gaffer.NameValuePlug( "localAttr1", IECore.IntData( 0 ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		groupAttr["attributes"].addChild( groupAttrPlug )
		groupAttrFilter = GafferScene.PathFilter()
		groupAttr["filter"].setInput( groupAttrFilter["out"] )
		groupAttrFilter["paths"].setValue( IECore.StringVectorData( [ "/group" ] ) )

		sphereAttr = GafferScene.CustomAttributes()
		sphereAttrPlug = Gaffer.NameValuePlug( "user:localAttr2", IECore.IntData( 0 ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		sphereAttr["attributes"].addChild( sphereAttrPlug )
		sphereAttrFilter = GafferScene.PathFilter()
		sphereAttr["filter"].setInput( sphereAttrFilter["out"] )
		sphereAttrFilter["paths"].setValue( IECore.StringVectorData( [ "/group/sphere" ] ) )

		globalAttr["in"].setInput( sphereSet["out"] )
		groupAttr["in"].setInput( globalAttr["out"] )
		sphereAttr["in"].setInput( groupAttr["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( sphereAttr["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

		capturedSphere = renderer.capturedObject( "/group/sphere" )

		self.assertEqual( capturedSphere.numAttributeEdits(), 1 )
		self.assertEqual(
			capturedSphere.capturedAttributes().attributes(),
			IECore.CompoundObject( {
				"user:globalAttr" : IECore.IntData( 0 ),
				"localAttr1" : IECore.IntData( 0 ),
				"user:localAttr2" : IECore.IntData( 0 ),
				"sets" : IECore.InternedStringVectorData( [ "spheres" ] )
			} )
		)

		sphereAttrPlug["value"].setValue( 1 )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 2 )
		self.assertEqual(
			capturedSphere.capturedAttributes().attributes(),
			IECore.CompoundObject( {
				"user:globalAttr" : IECore.IntData( 0 ),
				"localAttr1" : IECore.IntData( 0 ),
				"user:localAttr2" : IECore.IntData( 1 ),
				"sets" : IECore.InternedStringVectorData( [ "spheres" ] )
			} )
		)

		groupAttrPlug["value"].setValue( 2 )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 3 )
		self.assertEqual(
			capturedSphere.capturedAttributes().attributes(),
			IECore.CompoundObject( {
				"user:globalAttr" : IECore.IntData( 0 ),
				"localAttr1" : IECore.IntData( 2 ),
				"user:localAttr2" : IECore.IntData( 1 ),
				"sets" : IECore.InternedStringVectorData( [ "spheres" ] )
			} )
		)

		globalAttrPlug["value"].setValue( 3 )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 4 )
		self.assertEqual(
			capturedSphere.capturedAttributes().attributes(),
			IECore.CompoundObject( {
				"user:globalAttr" : IECore.IntData( 3 ),
				"localAttr1" : IECore.IntData( 2 ),
				"user:localAttr2" : IECore.IntData( 1 ),
				"sets" : IECore.InternedStringVectorData( [ "spheres" ] )
			} )
		)

		sphereSet["enabled"].setValue( False )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 5 )
		self.assertEqual(
			capturedSphere.capturedAttributes().attributes(),
			IECore.CompoundObject( {
				"user:globalAttr" : IECore.IntData( 3 ),
				"localAttr1" : IECore.IntData( 2 ),
				"user:localAttr2" : IECore.IntData( 1 ),
				"sets" : IECore.InternedStringVectorData( [ ] )
			} )
		)

		options["options"]["render:camera"]["enabled"].setValue( True )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 5 )

		options["options"]["render:camera"]["value"].setValue( "/camera" )
		controller.update()

		self.assertEqual( capturedSphere.numAttributeEdits(), 5 )

		del capturedSphere

	def testNullObjects( self ) :

		camera = GafferScene.Camera()
		sphere = GafferScene.Sphere()
		light = GafferSceneTest.TestLight()
		light.loadShader( "simpleLight" )

		lightAttr = GafferScene.StandardAttributes()
		lightAttr["in"].setInput( sphere["out"] )
		lightAttr["attributes"]["linkedLights"]["enabled"].setValue( True )
		lightAttr["attributes"]["linkedLights"]["value"].setValue( "defaultLights" )

		group = GafferScene.Group()
		group["in"][0].setInput( camera["out"] )
		group["in"][1].setInput( sphere["out"] )
		group["in"][2].setInput( light["out"] )

		allFilter = GafferScene.PathFilter()
		allFilter["paths"].setValue( IECore.StringVectorData( [ "..." ] ) )

		attr = GafferScene.CustomAttributes()
		unrenderableAttrPlug = Gaffer.NameValuePlug( "cr:unrenderable", IECore.BoolData( True ), flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
		attr["attributes"].addChild( unrenderableAttrPlug )
		attr["filter"].setInput( allFilter["out"] )
		attr["in"].setInput( group["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( attr["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

	def testBlur( self ) :

		sphere = GafferScene.Sphere()
		sphere["type"].setValue( sphere.Type.Primitive )
		sphereFilter = GafferScene.PathFilter()
		sphereFilter["paths"].setValue( IECore.StringVectorData( [ "/sphere" ] ) )
		sphereAttributes = GafferScene.StandardAttributes()
		sphereAttributes["in"].setInput( sphere["out"] )
		sphereAttributes["filter"].setInput( sphereFilter["out"] )

		group = GafferScene.Group()
		group["in"][0].setInput( sphereAttributes["out"] )
		groupFilter = GafferScene.PathFilter()
		groupFilter["paths"].setValue( IECore.StringVectorData( [ "/group" ] ) )
		groupAttributes = GafferScene.StandardAttributes()
		groupAttributes["in"].setInput( group["out"] )
		groupAttributes["filter"].setInput( groupFilter["out"] )

		options = GafferScene.StandardOptions()
		options["in"].setInput( groupAttributes["out"] )

		# Animated source for testing
		frame = GafferTest.FrameNode()

		# Source that isn't animated, but has an animated hash
		dummyFrame = Gaffer.Node()
		dummyFrame["output"] = Gaffer.FloatPlug()
		dummyFrame["expression"] = Gaffer.Expression()
		dummyFrame["expression"].setExpression( 'parent["output"] = context.getFrame() * 0 + 3' )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( options["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )
		controller.update()

		def assertMotionSamples( expectedSamples, expectedSampleTimes, deform) :

			capturedSphere = renderer.capturedObject( "/group/sphere" )
			self.assertIsNotNone( capturedSphere )

			if deform:
				samples = [ i.radius() for i in capturedSphere.capturedSamples() ]
				times = capturedSphere.capturedSampleTimes()
			else:
				samples = [ i.translation().x for i in capturedSphere.capturedTransforms() ]
				times = capturedSphere.capturedTransformTimes()

			self.assertEqual( len( samples ), len( expectedSamples ) )
			for (i,j) in zip( samples, expectedSamples ):
				self.assertAlmostEqual( i, j, places = 6 )

			self.assertEqual( len( times ), len( expectedSampleTimes ) )
			for (i,j) in zip( times, expectedSampleTimes ):
				self.assertAlmostEqual( i, j, places = 6 )

		# INITIAL TRANSFORM TESTS

		assertMotionSamples( [ 0 ], [ 1 ], False )
		sphere["transform"]["translate"]["x"].setValue( 2 )
		controller.update()
		assertMotionSamples( [ 2 ], [ 1 ], False )

		# Hook up animated value, but blur not turned on yet
		sphere["transform"]["translate"]["x"].setInput( frame["output"] )
		controller.update()
		assertMotionSamples( [ 1 ], [ 1 ], False )

		# Test blur.
		options["options"]["render:transformBlur"]["enabled"].setValue( True )
		options["options"]["render:transformBlur"]["value"].setValue( True )
		controller.update()
		assertMotionSamples( [ 0.75, 1.25 ], [ 0.75, 1.25 ], False )

		# Test blur on but no movement
		sphere["transform"]["translate"]["x"].setInput( None )
		controller.update()
		assertMotionSamples( [ 2 ], [ 1 ], False )

		# We get a single sample out even if the transform hash is changing but the transform isn't
		sphere["transform"]["translate"]["x"].setInput( dummyFrame["output"] )
		controller.update()
		assertMotionSamples( [ 3 ], [ 1 ], False )

		# INITIAL DEFORMATION TESTS
		# Test non-blurred updates.

		assertMotionSamples( [ 1 ], [ 1 ], True )
		sphere["radius"].setValue( 2 )
		controller.update()
		assertMotionSamples( [ 2 ], [ 1 ], True )

		# Hook up animated value, but blur not turned on yet
		sphere["radius"].setInput( frame["output"] )
		controller.update()
		assertMotionSamples( [ 1 ], [ 1 ], True )

		# Test deformation blur.
		options["options"]["render:deformationBlur"]["enabled"].setValue( True )
		options["options"]["render:deformationBlur"]["value"].setValue( True )
		controller.update()
		assertMotionSamples( [ 0.75, 1.25 ], [ 0.75, 1.25 ], True )

		# Test deformation blur on but no deformation
		sphere["radius"].setInput( None )
		controller.update()
		assertMotionSamples( [ 2 ], [ 0.75 ], True )


		# Test shutter
		sphere["transform"]["translate"]["x"].setInput( frame["output"] )
		sphere["radius"].setInput( frame["output"] )
		options["options"]["render:shutter"]["enabled"].setValue( True )
		options["options"]["render:shutter"]["value"].setValue( imath.V2f( -0.7, 0.4 ) )
		controller.update()
		assertMotionSamples( [ 0.3, 1.4 ], [ 0.3, 1.4 ], False )
		assertMotionSamples( [ 0.3, 1.4 ], [ 0.3, 1.4 ], True )

		# Test with camera shutter
		camera = GafferScene.Camera()
		group["in"][1].setInput( camera["out"] )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/group/camera" ).capturedSamples()[0].getShutter(), imath.V2f( 0.3, 1.4 ) )

		options["options"]["render:camera"]["enabled"].setValue( True )
		options["options"]["render:camera"]["value"].setValue( "/group/camera" )
		controller.update()
		assertMotionSamples( [ 0.3, 1.4 ], [ 0.3, 1.4 ], False )
		assertMotionSamples( [ 0.3, 1.4 ], [ 0.3, 1.4 ], True )
		camera['renderSettingOverrides']['shutter']["enabled"].setValue( True )
		camera['renderSettingOverrides']['shutter']["value"].setValue( imath.V2f( -0.5, 0.5 ) )
		controller.update()
		assertMotionSamples( [ 0.5, 1.5 ], [ 0.5, 1.5 ], False )
		assertMotionSamples( [ 0.5, 1.5 ], [ 0.5, 1.5 ], True )
		self.assertEqual( renderer.capturedObject( "/group/camera" ).capturedSamples()[0].getShutter(), imath.V2f( 0.5, 1.5 ) )

		# Test attribute controls
		camera['renderSettingOverrides']['shutter']["enabled"].setValue( False )
		options["options"]["render:shutter"]["value"].setValue( imath.V2f( -0.4, 0.4 ) )
		controller.update()
		assertMotionSamples( [ 0.6, 1.4 ], [ 0.6, 1.4 ], False )
		assertMotionSamples( [ 0.6, 1.4 ], [ 0.6, 1.4 ], True )

		groupAttributes["attributes"]["gaffer:transformBlur"]["enabled"].setValue( True )
		groupAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( False )
		controller.update()
		assertMotionSamples( [ 1 ], [ 1 ], False )
		sphereAttributes["attributes"]["gaffer:transformBlur"]["enabled"].setValue( True )
		controller.update()
		assertMotionSamples( [ 0.6, 1.4 ], [ 0.6, 1.4 ], False )

		groupAttributes["attributes"]["gaffer:deformationBlur"]["enabled"].setValue( True )
		groupAttributes["attributes"]["gaffer:deformationBlur"]["value"].setValue( False )
		controller.update()
		assertMotionSamples( [ 1 ], [ 1 ], True )
		sphereAttributes["attributes"]["gaffer:deformationBlur"]["enabled"].setValue( True )
		controller.update()
		assertMotionSamples( [ 0.6, 1.4 ], [ 0.6, 1.4 ], True )

		groupAttributes["attributes"]["gaffer:transformBlurSegments"]["enabled"].setValue( True )
		groupAttributes["attributes"]["gaffer:transformBlurSegments"]["value"].setValue( 4 )
		groupAttributes["attributes"]["gaffer:deformationBlurSegments"]["enabled"].setValue( True )
		groupAttributes["attributes"]["gaffer:deformationBlurSegments"]["value"].setValue( 2 )
		controller.update()
		assertMotionSamples( [ 0.6, 0.8, 1.0, 1.2, 1.4 ], [ 0.6, 0.8, 1.0, 1.2, 1.4 ], False )
		assertMotionSamples( [ 0.6, 1.0, 1.4 ], [ 0.6, 1.0, 1.4 ], True )

		sphereAttributes["attributes"]["gaffer:transformBlurSegments"]["enabled"].setValue( True )
		sphereAttributes["attributes"]["gaffer:transformBlurSegments"]["value"].setValue( 2 )
		sphereAttributes["attributes"]["gaffer:deformationBlurSegments"]["enabled"].setValue( True )
		sphereAttributes["attributes"]["gaffer:deformationBlurSegments"]["value"].setValue( 4 )
		controller.update()
		assertMotionSamples( [ 0.6, 1.0, 1.4 ], [ 0.6, 1.0, 1.4 ], False )
		assertMotionSamples( [ 0.6, 0.8, 1.0, 1.2, 1.4 ], [ 0.6, 0.8, 1.0, 1.2, 1.4 ], True )

		groupAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( True )
		groupAttributes["attributes"]["gaffer:deformationBlur"]["value"].setValue( True )
		sphereAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( False )
		sphereAttributes["attributes"]["gaffer:deformationBlur"]["value"].setValue( False )
		controller.update()
		assertMotionSamples( [ 1.0 ], [ 1.0 ], False )
		assertMotionSamples( [ 1.0 ], [ 1.0 ], True )

		# Apply transformation to group instead of sphere, giving the same results
		sphere["transform"]["translate"]["x"].setInput( None )
		sphere["transform"]["translate"]["x"].setValue( 0 )
		group["transform"]["translate"]["x"].setInput( frame["output"] )

		groupAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( True )
		sphereAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( False )
		sphereAttributes["attributes"]["gaffer:transformBlurSegments"]["enabled"].setValue( False )
		controller.update()
		assertMotionSamples( [ 0.6, 0.8, 1.0, 1.2, 1.4 ], [ 0.6, 0.8, 1.0, 1.2, 1.4 ], False )

		# Override transform segments on sphere
		sphereAttributes["attributes"]["gaffer:transformBlur"]["value"].setValue( True )
		sphereAttributes["attributes"]["gaffer:transformBlurSegments"]["enabled"].setValue( True )
		sphereAttributes["attributes"]["gaffer:transformBlurSegments"]["value"].setValue( 1 )
		controller.update()
		# Very counter-intuitively, this does nothing, because the sphere is not moving
		assertMotionSamples( [ 0.6, 0.8, 1.0, 1.2, 1.4 ], [ 0.6, 0.8, 1.0, 1.2, 1.4 ], False )

		# But then if the sphere moves, the sample count does take affect
		sphere["transform"]["translate"]["y"].setInput( frame["output"] )
		controller.update()
		assertMotionSamples( [ 0.6, 1.4 ], [ 0.6, 1.4 ], False )

	def testCoordinateSystem( self ) :

		coordinateSystem = GafferScene.CoordinateSystem()
		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( coordinateSystem["out"], Gaffer.Context(), renderer )
		controller.update()

		capturedObject = renderer.capturedObject( "/coordinateSystem" )
		self.assertEqual( capturedObject.capturedSamples(), [ coordinateSystem["out"].object( "/coordinateSystem" ) ] )

	def testFailedAttributeEdit( self ) :

		sphere = GafferScene.Sphere()

		attributes = GafferScene.CustomAttributes()
		attributes["in"].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( attributes["out"], Gaffer.Context(), renderer )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/sphere" ).numAttributeEdits(), 1 )

		# Successful edit should just update the object in place and
		# increment `numAttributeEdits()`.

		attributes["attributes"].addChild( Gaffer.NameValuePlug( "test", 10 ) )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/sphere" ).numAttributeEdits(), 2 )
		self.assertEqual( renderer.capturedObject( "/sphere" ).capturedAttributes().attributes()["test"], IECore.IntData( 10 ) )

		# Failed edit should replace the object, so `numAttributeEdits()` should
		# be reset to 1.

		attributes["attributes"].addChild( Gaffer.NameValuePlug( "cr:uneditable", 10 ) )
		with IECore.CapturingMessageHandler() as mh :
			controller.update()

		self.assertEqual( renderer.capturedObject( "/sphere" ).numAttributeEdits(), 1 )
		self.assertEqual( renderer.capturedObject( "/sphere" ).capturedAttributes().attributes()["cr:uneditable"], IECore.IntData( 10 ) )

		self.assertEqual( len( mh.messages ), 1 )
		self.assertEqual( mh.messages[0].message, "1 attribute edit required geometry to be regenerated" )

		# Adding `cr:unrenderable` should also cause an edit failure, because such
		# objects can't be rendered. But this time the object should be removed
		# and not replaced.

		attributes["attributes"].addChild( Gaffer.NameValuePlug( "cr:unrenderable", True ) )
		with IECore.CapturingMessageHandler() as mh :
			controller.update()

		self.assertIsNone( renderer.capturedObject( "/sphere" ) )

	def testIDs( self ) :

		cube = GafferScene.Cube()
		sphere = GafferScene.Sphere()
		plane = GafferScene.Plane()

		group = GafferScene.Group()
		group["in"][0].setInput( cube["out"] )
		group["in"][1].setInput( sphere["out"] )
		group["in"][2].setInput( plane["out"] )

		outputs = GafferScene.Outputs()
		outputs["in"].setInput( group["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( outputs["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )

		controller.update()
		self.assertIsNone( controller.renderManifest() )

		controller.setManifestRequired( True )

		paths = [ "/group/cube", "/group/sphere", "/group/plane" ]

		# The manifest is immediately available, but it won't be populated until the controller updates
		self.assertEqual( controller.renderManifest().size(), 0 )
		for path in paths :
			self.assertEqual(
				controller.renderManifest().idForPath( path ), 0
			)

		controller.update()
		self.assertEqual( controller.renderManifest().size(), 3 )
		for path in paths :
			self.assertNotEqual(
				controller.renderManifest().idForPath( path ), 0
			)
			self.assertEqual(
				controller.renderManifest().pathForID( renderer.capturedObject( path ).id() ),
				path
			)
			self.assertEqual(
				controller.renderManifest().idForPath( path ),
				renderer.capturedObject( path ).id()
			)

		self.assertIsNone( controller.renderManifest().pathForID( 0 ) )
		self.assertIsNone( controller.renderManifest().pathForID( 4 ) )
		self.assertEqual( 0, controller.renderManifest().idForPath( "/no/object/here" ) )
		self.assertEqual( 0, controller.renderManifest().idForPath( "/no/object/here" ) )
		self.assertNotEqual( 0, controller.renderManifest().acquireID( "/might/exist/later/and/want/id/now" ) )

		self.assertEqual(
			controller.renderManifest().pathsForIDs( [
				renderer.capturedObject( p ).id() for p in paths
			] ),
			IECore.PathMatcher( paths )
		)

		self.assertEqual(
			set( controller.renderManifest().idsForPaths( IECore.PathMatcher( paths ) ) ),
			{ renderer.capturedObject( p ).id() for p in paths }
		)

		plane["enabled"].setValue( False )

		controller.update()

		# We've now removed an object, but we don't bother removing entries from the existing manifest
		self.assertEqual( controller.renderManifest().size(), 4 )

		# If we don't require the manifest, it will be deleted
		controller.setManifestRequired( False )
		controller.update()
		self.assertIsNone( controller.renderManifest() )


		# Rather than explicitly calling setManifestRequired, the other way of requiring a manifest is by
		# adding an id output.
		outputs.addOutput( "id", IECoreScene.Output( "test", "ieDisplay", "float id", {} ) )

		controller.update()

		# Now that the manifest has been regenerated, we only have the 2 objects that actually exist in the scene currently.
		self.assertEqual( controller.renderManifest().size(), 2 )


	def testProgressCallback( self ) :

		script = Gaffer.ScriptNode()

		script["sphere"] = GafferScene.Sphere()
		script["group"] = GafferScene.Group()
		script["group"]["in"][0].setInput( script["sphere"]["out"] )
		script["group"]["in"][1].setInput( script["sphere"]["out"] )
		script["group"]["in"][2].setInput( script["sphere"]["out"] )

		script["allFilter"] = GafferScene.PathFilter()
		script["allFilter"]["paths"].setValue( IECore.StringVectorData( [ "/*", "/*/*" ] ) )

		script["transform"] = GafferScene.Transform()
		script["transform"]["in"].setInput( script["group"]["out"] )
		script["transform"]["filter"].setInput( script["allFilter"]["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( script["transform"]["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )

		statuses = []
		def callback( status ) :

			statuses.append( status )

		# First update should yield one call per location (including the root),
		# plus one for completion.
		controller.update( callback )
		Status = Gaffer.BackgroundTask.Status
		self.assertEqual( statuses, [ Status.Running ] * 5 + [ Status.Completed ] )

		# Next update should go straight to completion, because nothing has
		# changed.
		del statuses[:]
		controller.update( callback )
		self.assertEqual( statuses, [ Status.Completed ] )

		# Move everything and do a partial update. We expect updates only to the
		# path we requested, and it's ancestors (not including the root, because
		# its transform hasn't changed).
		del statuses[:]
		script["transform"]["transform"]["translate"]["x"].setValue( 1 )
		controller.updateMatchingPaths( IECore.PathMatcher( [ "/group/sphere" ] ), callback )
		self.assertEqual( statuses, [ Status.Running ] * 2 + [ Status.Completed ] )

		# Move everything again and do a background update with a priority path.
		# We expect updates to all locations (except the root, because its transform
		# hasn't changed).
		del statuses[:]
		script["transform"]["transform"]["translate"]["x"].setValue( 2 )
		task = controller.updateInBackground( callback, priorityPaths = IECore.PathMatcher( [ "/group/sphere" ] ) )
		task.wait()
		self.assertEqual( statuses, [ Status.Running ] * 4 + [ Status.Completed ] )

	def testLightMute( self ) :

		#   Light					light:mute	Muted Result
		#   --------------------------------------------------------
		# - lightMute				True				True
		# - light					undefined			undefined
		# - lightMute2				True				True
		# - lightMute3				True				True
		# --- lightMute3Child		False				False
		# - light2					undefined			undefined
		# --- light2ChildMute		True				True
		# --- light2Child			False				False
		# - groupMute				True				--
		# --- lightGroupMuteChild	undefined			True (inherited)

		lightMute = GafferSceneTest.TestLight()
		lightMute.loadShader( "simpleLight" )
		lightMute["name"].setValue( "lightMute" )
		light = GafferSceneTest.TestLight()
		light.loadShader( "simpleLight" )
		light["name"].setValue( "light" )
		lightMute2 = GafferSceneTest.TestLight()
		lightMute2.loadShader( "simpleLight" )
		lightMute2["name"].setValue( "lightMute2" )
		lightMute3 = GafferSceneTest.TestLight()
		lightMute3.loadShader( "simpleLight" )
		lightMute3["name"].setValue( "lightMute3" )
		lightMute3Child = GafferSceneTest.TestLight()
		lightMute3Child.loadShader( "simpleLight" )
		lightMute3Child["name"].setValue( "lightMute3Child" )
		light2 = GafferSceneTest.TestLight()
		light2.loadShader( "simpleLight" )
		light2["name"].setValue( "light2" )
		light2ChildMute = GafferSceneTest.TestLight()
		light2ChildMute.loadShader( "simpleLight" )
		light2ChildMute["name"].setValue( "light2ChildMute" )
		light2Child = GafferSceneTest.TestLight()
		light2Child.loadShader( "simpleLight" )
		light2Child["name"].setValue( "light2Child" )
		lightGroupMuteChild = GafferSceneTest.TestLight()
		lightGroupMuteChild.loadShader( "simpleLight" )
		lightGroupMuteChild["name"].setValue( "lightGroupMuteChild" )

		parent = GafferScene.Parent()
		parent["parent"].setValue( "/" )
		parent["children"][0].setInput( lightMute["out"] )
		parent["children"][1].setInput( light["out"] )
		parent["children"][2].setInput( lightMute2["out"] )
		parent["children"][3].setInput( lightMute3["out"] )

		lightMute3Parent = GafferScene.Parent()
		lightMute3Parent["in"].setInput( parent["out"] )
		lightMute3Parent["parent"].setValue( "/lightMute3" )
		lightMute3Parent["children"][0].setInput( lightMute3Child["out"] )

		parent["children"][4].setInput( light2["out"] )

		light2Parent = GafferScene.Parent()
		light2Parent["in"].setInput( lightMute3Parent["out"] )
		light2Parent["parent"].setValue( "/light2" )
		light2Parent["children"][0].setInput( light2ChildMute["out"] )
		light2Parent["children"][1].setInput( light2Child["out"] )

		groupMute = GafferScene.Group()
		groupMute["name"].setValue( "groupMute" )
		groupMute["in"][0].setInput( lightGroupMuteChild["out"] )

		parent["children"][5].setInput( groupMute["out"] )

		unMuteFilter = GafferScene.PathFilter()
		unMuteFilter["paths"].setValue(
			IECore.StringVectorData( [ "/lightMute3/lightMute3Child", "/light2/light2Child" ] )
		)
		unMuteAttributes = GafferScene.CustomAttributes()
		unMuteAttributes["in"].setInput( light2Parent["out"] )
		unMuteAttributes["filter"].setInput( unMuteFilter["out"] )
		unMuteAttributes["attributes"].addChild( Gaffer.NameValuePlug( "light:mute", False ) )

		muteFilter = GafferScene.PathFilter()
		muteFilter["paths"].setValue(
			IECore.StringVectorData( [ "/lightMute", "/lightMute2", "/lightMute3", "/light2/light2ChildMute", "/groupMute" ] )
		)
		muteAttributes = GafferScene.CustomAttributes()
		muteAttributes["in"].setInput( unMuteAttributes["out"] )
		muteAttributes["filter"].setInput( muteFilter["out"] )
		muteAttributes["attributes"].addChild( Gaffer.NameValuePlug( "light:mute", True ) )

		# Make sure we got the hierarchy and attributes right
		self.assertEqual(
			parent["out"].childNames( "/" ),
			IECore.InternedStringVectorData( [ "lightMute", "light", "lightMute2", "lightMute3", "light2", "groupMute", ] )
		)
		self.assertEqual(
			muteAttributes["out"].childNames( "/lightMute3" ),
			IECore.InternedStringVectorData( [ "lightMute3Child", ] )
		)
		self.assertEqual(
			muteAttributes["out"].childNames( "/light2" ),
			IECore.InternedStringVectorData( [ "light2ChildMute", "light2Child", ] )
		)
		self.assertEqual(
			muteAttributes["out"].childNames( "/groupMute" ),
			IECore.InternedStringVectorData( [ "lightGroupMuteChild", ] )
		)
		self.assertTrue( muteAttributes["out"].attributes( "/lightMute" )["light:mute"].value )
		self.assertNotIn( "light:mute", muteAttributes["out"].attributes( "/light" ) )
		self.assertTrue( muteAttributes["out"].attributes( "/lightMute2" )["light:mute"].value )
		self.assertTrue( muteAttributes["out"].attributes( "/lightMute3" )["light:mute"].value )
		self.assertFalse( muteAttributes["out"].attributes( "/lightMute3/lightMute3Child" )["light:mute"].value )
		self.assertNotIn( "light:mute", muteAttributes["out"].attributes( "/light2" ) )
		self.assertTrue( muteAttributes["out"].attributes( "/light2/light2ChildMute" )["light:mute"].value )
		self.assertFalse( muteAttributes["out"].attributes( "/light2/light2Child" )["light:mute"].value )
		self.assertTrue( muteAttributes["out"].attributes( "/groupMute" )["light:mute"].value )
		self.assertNotIn( "light:mute", muteAttributes["out"].attributes( "/groupMute/lightGroupMuteChild" ) )
		self.assertTrue( muteAttributes["out"].fullAttributes( "/groupMute/lightGroupMuteChild" ) )

		# Output the lights to the renderer

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( muteAttributes["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )
		controller.update()

		self.assertTrue( renderer.capturedObject( "/lightMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertNotIn( "light:mute", renderer.capturedObject( "/light" ).capturedAttributes().attributes() )
		self.assertTrue( renderer.capturedObject( "/lightMute2" ).capturedAttributes().attributes()["light:mute"] .value)
		self.assertTrue( renderer.capturedObject( "/lightMute3" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/lightMute3/lightMute3Child" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertNotIn( "light:mute", renderer.capturedObject( "/light2" ).capturedAttributes().attributes() )
		self.assertTrue( renderer.capturedObject( "/light2/light2ChildMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/light2/light2Child" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/groupMute/lightGroupMuteChild" ).capturedAttributes().attributes()["light:mute"].value )

		# Changing the muted lights should update

		#   Light					light:mute	Muted Result
		#   --------------------------------------------------------
		# - lightMute				False				False
		# - light					False				False
		# - lightMute2				False				False
		# - lightMute3				False				False
		# --- lightMute3Child		True				True
		# - light2					False				False
		# --- light2ChildMute		False				False
		# --- light2Child			True				True
		# - groupMute				False				--
		# --- lightGroupMuteChild	undefined			False

		muteFilter["paths"].setValue(
			IECore.StringVectorData(
				[
					"/lightMute3/lightMute3Child",
					"/light2/light2Child"
				]
			)
		)
		unMuteFilter["paths"].setValue(
			IECore.StringVectorData(
				[
					"/lightMute",
					"/light",
					"/lightMute2",
					"/lightMute3",
					"/light2",
					"/light2/light2ChildMute",
					"/groupMute",
				]
			)
		)
		controller.update()

		self.assertFalse( renderer.capturedObject( "/lightMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/light" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/lightMute2" ).capturedAttributes().attributes()["light:mute"] .value)
		self.assertFalse( renderer.capturedObject( "/lightMute3" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute3/lightMute3Child" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/light2" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/light2/light2ChildMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/light2/light2Child" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/groupMute/lightGroupMuteChild" ).capturedAttributes().attributes()["light:mute"].value )



	def testLightSolo( self ) :

		#   Light                       light:mute      soloLights  Mute Result
		#   ---------------------------------------------------------------------------
		# - lightSolo                   undefined       in          False
		# - light                       undefined       out         True
		# - lightSolo2                  False           in          False
		# - lightMute                   True            out         True
		# --- lightMuteChild            undefined       out         True
		# --- lightMuteChildSolo        undefined       in          True
		# - lightMuteSolo               True            in          True
		# --- lightMuteSoloChild        undefined       out         True
		# --- lightMuteSoloChildSolo    undefined       in          True
		# - groupMute                   True            out         --
		# --- lightGroupMuteChildSolo   undefined       in          True

		lightSolo = GafferSceneTest.TestLight()
		lightSolo.loadShader( "simpleLight" )
		lightSolo["name"].setValue( "lightSolo" )
		light = GafferSceneTest.TestLight()
		light.loadShader( "simpleLight" )
		light["name"].setValue( "light" )
		lightSolo2 = GafferSceneTest.TestLight()
		lightSolo2.loadShader( "simpleLight" )
		lightSolo2["name"].setValue( "lightSolo2" )
		lightMute = GafferSceneTest.TestLight()
		lightMute.loadShader( "simpleLight" )
		lightMute["name"].setValue( "lightMute" )
		lightMuteChild = GafferSceneTest.TestLight()
		lightMuteChild.loadShader( "simpleLight" )
		lightMuteChild["name"].setValue( "lightMuteChild" )
		lightMuteChildSolo = GafferSceneTest.TestLight()
		lightMuteChildSolo.loadShader( "simpleLight" )
		lightMuteChildSolo["name"].setValue( "lightMuteChildSolo" )
		lightMuteSolo = GafferSceneTest.TestLight()
		lightMuteSolo.loadShader( "simpleLight" )
		lightMuteSolo["name"].setValue( "lightMuteSolo" )
		lightMuteSoloChild = GafferSceneTest.TestLight()
		lightMuteSoloChild.loadShader( "simpleLight" )
		lightMuteSoloChild["name"].setValue( "lightMuteSoloChild" )
		lightMuteSoloChildSolo = GafferSceneTest.TestLight()
		lightMuteSoloChildSolo.loadShader( "simpleLight" )
		lightMuteSoloChildSolo["name"].setValue( "lightMuteSoloChildSolo" )
		lightGroupMuteChildSolo = GafferSceneTest.TestLight()
		lightGroupMuteChildSolo.loadShader( "simpleLight" )
		lightGroupMuteChildSolo["name"].setValue( "lightGroupMuteChildSolo" )

		parent = GafferScene.Parent()
		parent["parent"].setValue( "/" )
		parent["children"][0].setInput( lightSolo["out"] )
		parent["children"][1].setInput( light["out"] )
		parent["children"][2].setInput( lightSolo2["out"] )

		parent["children"][3].setInput( lightMute["out"] )

		lightMuteParent = GafferScene.Parent()
		lightMuteParent["in"].setInput( parent["out"] )
		lightMuteParent["parent"].setValue( "/lightMute" )
		lightMuteParent["children"][0].setInput( lightMuteChild["out"] )
		lightMuteParent["children"][1].setInput( lightMuteChildSolo["out"] )

		parent["children"][4].setInput( lightMuteSolo["out"] )

		lightMuteSoloParent = GafferScene.Parent()
		lightMuteSoloParent["in"].setInput( lightMuteParent["out"] )
		lightMuteSoloParent["parent"].setValue( "/lightMuteSolo" )
		lightMuteSoloParent["children"][0].setInput( lightMuteSoloChild["out"] )
		lightMuteSoloParent["children"][1].setInput( lightMuteSoloChildSolo["out"] )

		groupMute = GafferScene.Group()
		groupMute["name"].setValue( "groupMute" )
		groupMute["in"][0].setInput( lightGroupMuteChildSolo["out"] )

		parent["children"][5].setInput( groupMute["out"] )

		unMuteFilter = GafferScene.PathFilter()
		unMuteFilter["paths"].setValue(
			IECore.StringVectorData( [ "/lightSolo2" ] )
		)
		unMuteAttributes = GafferScene.CustomAttributes()
		unMuteAttributes["in"].setInput( lightMuteSoloParent["out"] )
		unMuteAttributes["filter"].setInput( unMuteFilter["out"] )
		unMuteAttributes["attributes"].addChild( Gaffer.NameValuePlug( "light:mute", False ) )

		muteFilter = GafferScene.PathFilter()
		muteFilter["paths"].setValue(
			IECore.StringVectorData( [ "/lightMute", "/lightMuteSolo", "/groupMute" ] )
		)
		muteAttributes = GafferScene.CustomAttributes()
		muteAttributes["in"].setInput( unMuteAttributes["out"] )
		muteAttributes["filter"].setInput( muteFilter["out"] )
		muteAttributes["attributes"].addChild( Gaffer.NameValuePlug( "light:mute", True ) )

		soloFilter = GafferScene.PathFilter()
		soloFilter["paths"].setValue(
			IECore.StringVectorData(
				[
					"/lightSolo",
					"/lightSolo2",
					"/lightMute/lightMuteChildSolo",
					"/lightMuteSolo",
					"/lightMuteSolo/lightMuteSoloChildSolo",
					"/groupMute/lightGroupMuteChildSolo",
				]
			)
		)

		soloSet = GafferScene.Set()
		soloSet["in"].setInput( muteAttributes["out"])
		soloSet["name"].setValue( "soloLights" )
		soloSet["filter"].setInput( soloFilter["out"] )

		# Make sure we got the hierarchy, attributes and set right
		self.assertEqual(
			parent["out"].childNames( "/" ),
			IECore.InternedStringVectorData( [ "lightSolo", "light", "lightSolo2", "lightMute", "lightMuteSolo", "groupMute", ] )
		)
		self.assertEqual(
			soloSet["out"].childNames( "/lightMute" ),
			IECore.InternedStringVectorData( [ "lightMuteChild", "lightMuteChildSolo", ] )
		)
		self.assertEqual(
			soloSet["out"].childNames( "/lightMuteSolo" ),
			IECore.InternedStringVectorData( [ "lightMuteSoloChild", "lightMuteSoloChildSolo", ] )
		)
		self.assertEqual(
			soloSet["out"].childNames( "/groupMute" ),
			IECore.InternedStringVectorData( [ "lightGroupMuteChildSolo", ] )
		)
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/lightSolo" ) )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/light" ) )
		self.assertFalse( soloSet["out"].attributes( "/lightSolo2" )["light:mute"].value )
		self.assertTrue( soloSet["out"].attributes( "/lightMute" )["light:mute"].value )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/lightMute/lightMuteChild" ) )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/lightMute/lightMuteChildSolo" ) )
		self.assertTrue( soloSet["out"].attributes( "/lightMuteSolo" )["light:mute"].value )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/lightMuteSolo/lightMuteSoloChild" ) )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/lightMuteSolo/lightMuteSoloChildSolo" ) )
		self.assertTrue( soloSet["out"].attributes( "/groupMute" )["light:mute"].value )
		self.assertNotIn( "light:mute", soloSet["out"].attributes( "/groupMute/lightGroupMuteChildSolo" ) )
		self.assertTrue( "light:mute", soloSet["out"].fullAttributes( "/groupMute/lightGroupMuteChildSolo" ) )

		self.assertEqual(
			sorted( soloSet["out"].set( "soloLights" ).value.paths() ),
			sorted(
				[
					"/lightSolo",
					"/lightSolo2",
					"/lightMute/lightMuteChildSolo",
					"/lightMuteSolo",
					"/lightMuteSolo/lightMuteSoloChildSolo",
					"/groupMute/lightGroupMuteChildSolo",
				]
			)
		)

		# Output the lights to the renderer

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( soloSet["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )
		controller.update()

		# Check that the output is correct

		self.assertFalse( renderer.capturedObject( "/lightSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/light" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/lightSolo2" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute/lightMuteChild" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute/lightMuteChildSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo/lightMuteSoloChild" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo/lightMuteSoloChildSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/groupMute/lightGroupMuteChildSolo" ).capturedAttributes().attributes()["light:mute"].value )

		#   Light                       light:mute      soloLights  Mute Result
		#   ---------------------------------------------------------------------------
		# - lightSolo                   undefined       out         True
		# - light                       undefined       in          False
		# - lightSolo2                  False           out         True
		# - lightMute                   True            in          True
		# --- lightMuteChild            undefined       in          True
		# --- lightMuteChildSolo        undefined       out         True
		# - lightMuteSolo               True            out         True
		# --- lightMuteSoloChild        undefined       in          True
		# --- lightMuteSoloChildSolo    undefined       out         True
		# - groupMute                   True            in          --
		# --- lightGroupMuteChildSolo   undefined       out         True

		soloFilter["paths"].setValue(
			IECore.StringVectorData(
				[
					"/light",
					"/lightMute",
					"/lightMute/lightMuteChild",
					"/lightMuteSolo/lightMuteSoloChild",
					"/groupMute",
				]
			)
		)
		controller.update()

		self.assertTrue( renderer.capturedObject( "/lightSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertFalse( renderer.capturedObject( "/light" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightSolo2" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute/lightMuteChild" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMute/lightMuteChildSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo/lightMuteSoloChild" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/lightMuteSolo/lightMuteSoloChildSolo" ).capturedAttributes().attributes()["light:mute"].value )
		self.assertTrue( renderer.capturedObject( "/groupMute/lightGroupMuteChildSolo" ).capturedAttributes().attributes()["light:mute"].value )

	def testSoloLightsSetUpdate( self ) :

		plane = GafferScene.Plane()

		group = GafferScene.Group()
		group["in"][0].setInput( plane["out"] )

		soloFilter = GafferScene.PathFilter()
		soloFilter["paths"].setValue( IECore.StringVectorData() )

		soloSet = GafferScene.Set()
		soloSet["in"].setInput( group["out"])
		soloSet["name"].setValue( "soloLights" )
		soloSet["filter"].setInput( soloFilter["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( soloSet["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )
		controller.update()

		# First time emitting the scene the attributes have been edited
		self.assertEqual( renderer.capturedObject( "/group/plane" ).numAttributeEdits(), 1 )

		# A scene update when the `soloLights` set was and is empty should not cause an update
		group["in"][1].setInput( plane["out"] )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/plane" ).numAttributeEdits(), 1 )

		# Changing the `soloLights` set should cause an update
		soloFilter["paths"].setValue( IECore.StringVectorData( [ "/group/plane" ] ) )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/plane" ).numAttributeEdits(), 2 )

		# Making it empty again should cause an update
		soloFilter["paths"].setValue( IECore.StringVectorData() )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/plane" ).numAttributeEdits(), 3 )

		# Going back to `soloLights` having been empty and currently empty should result in no update
		group["in"][2].setInput( plane["out"] )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/plane" ).numAttributeEdits(), 3 )

	def testExcludedLocationsHaveNoObject( self ) :

		plane = GafferScene.Plane()
		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( plane["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v = GafferScene.VisibleSet()
		v.exclusions.addPath( "/group/plane" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v.exclusions = IECore.PathMatcher( [ "/group" ] )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

		controller.setVisibleSet( GafferScene.VisibleSet() )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

	def testExcludedLocationBoundsVisibility( self ) :

		plane = GafferScene.Plane()
		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( plane["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 10 )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v = GafferScene.VisibleSet()
		v.exclusions.addPath( "/group/plane" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v.expansions.addPath( "/group" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/plane/__unexpandedChildren__" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v.expansions.removePath( "/group" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		v.exclusions = IECore.PathMatcher( [ "/group" ] )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/__unexpandedChildren__" ) )

		controller.setVisibleSet( GafferScene.VisibleSet() )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

	def testExcludedLocationPlaceholderMode( self ) :

		plane = GafferScene.Plane()
		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( plane["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/__unexpandedChildren__" ).capturedSamples()[0].getMode(), GafferScene.Private.IECoreScenePreview.Placeholder.Mode.Default )

		v = GafferScene.VisibleSet()
		v.exclusions.addPath( "/group" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/__unexpandedChildren__" ).capturedSamples()[0].getMode(), GafferScene.Private.IECoreScenePreview.Placeholder.Mode.Excluded )

		controller.setVisibleSet( GafferScene.VisibleSet() )
		controller.update()

		self.assertEqual( renderer.capturedObject( "/group/__unexpandedChildren__" ).capturedSamples()[0].getMode(), GafferScene.Private.IECoreScenePreview.Placeholder.Mode.Default )

	def testIncludeLocation( self ) :

		plane = GafferScene.Plane()
		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( plane["out"] )
		group["in"][1].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

		v = GafferScene.VisibleSet()
		v.inclusions.addPath( "/group/plane" )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

		v.inclusions = IECore.PathMatcher( [ "/group" ] )
		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		controller.setVisibleSet( GafferScene.VisibleSet() )
		controller.update()

		self.assertIsNone( renderer.capturedObject( "/group/plane" ) )
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

	def testDescendantVisibilityChangeDoesntUpdateObject( self ) :

		sphere = GafferScene.Sphere()
		group = GafferScene.Group()
		group["in"][0].setInput( sphere["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( group["out"], Gaffer.Context(), renderer )
		controller.update()

		v = GafferScene.VisibleSet()
		v.expansions = IECore.PathMatcher( [ "/group" ] )

		controller.setVisibleSet( v )
		controller.update()

		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )
		self.assertEqual( v.visibility( "/group/sphere" ), GafferScene.VisibleSet.Visibility( GafferScene.VisibleSet.Visibility.DrawMode.Visible, False ) )

		# Adding sphere to the VisibleSet `inclusions` will not change its drawMode but will change descendantVisibility
		v.inclusions = IECore.PathMatcher( [ "/group/sphere" ] )
		self.assertEqual( v.visibility( "/group/sphere" ), GafferScene.VisibleSet.Visibility( GafferScene.VisibleSet.Visibility.DrawMode.Visible, True ) )

		# As sphere's drawMode is unchanged, this update shouldn't result in any object hashes or computes
		Gaffer.ValuePlug.clearCache()
		Gaffer.ValuePlug.clearHashCache()
		with Gaffer.PerformanceMonitor() as monitor :
			controller.setVisibleSet( v )
			controller.update()

		self.assertEqual( monitor.plugStatistics( sphere["out"]["object"] ).hashCount, 0 )
		self.assertEqual( monitor.plugStatistics( sphere["out"]["object"] ).computeCount, 0 )

	def testIncludedPurposes( self ) :

		rootFilter = GafferScene.PathFilter()
		rootFilter["paths"].setValue( IECore.StringVectorData( [ "*" ] ) )

		sphere = GafferScene.Sphere()
		sphereAttributes = GafferScene.CustomAttributes()
		sphereAttributes["in"].setInput( sphere["out"] )
		sphereAttributes["filter"].setInput( rootFilter["out"] )

		group = GafferScene.Group()
		group["in"][0].setInput( sphereAttributes["out"] )
		groupAttributes = GafferScene.CustomAttributes()
		groupAttributes["in"].setInput( group["out"] )
		groupAttributes["filter"].setInput( rootFilter["out"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( groupAttributes["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )
		controller.update()

		# Should be visible by default - we haven't used any purpose attributes or options.

		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		# Should still be visible when we add a purpose of `render`, because that's included
		# in the default for `render:includedPurposes`.

		sphereAttributes["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "render", defaultEnabled = True ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		# But should be hidden when we add `render:includedPurposes` to exclude it.

		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( True )
		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "default", "proxy" ] ) )
		self.assertEqual(
			standardOptions["options"]["render:includedPurposes"]["value"].getValue(),
			IECore.StringVectorData( [ "default", "proxy" ] ),
		)
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

		# Should be shown again if we change purpose to one that is included.

		sphereAttributes["attributes"][0]["value"].setValue( "proxy" )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		# Shouldn't matter if parent has a purpose which is excluded, because local
		# purpose will override that.

		groupAttributes["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "render", defaultEnabled = True ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

		# Unless there is no local purpose, in which case we inherit the parent
		# purpose and will get hidden.

		sphereAttributes["attributes"][0]["enabled"].setValue( False )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNone( renderer.capturedObject( "/group/sphere" ) )

		# Reverting to no `includedPurposes` option should revert to showing
		# just `default` and `render`.

		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( False )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNotNone( renderer.capturedObject( "/group/sphere" ) )

	def testCapsuleRenderOptions( self ) :

		rootFilter = GafferScene.PathFilter()
		rootFilter["paths"].setValue( IECore.StringVectorData( [ "*" ] ) )

		cube = GafferScene.Cube()

		encapsulate = GafferScene.Encapsulate()
		encapsulate["in"].setInput( cube["out"] )
		encapsulate["filter"].setInput( rootFilter["out"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( encapsulate["out"] )
		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( True )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )

		def assertExpectedRenderOptions() :

			captured = renderer.capturedObject( "/cube" )
			self.assertIsNotNone( captured )
			self.assertEqual( len( captured.capturedSamples() ), 1 )
			self.assertIsInstance( captured.capturedSamples()[0], GafferScene.Capsule )
			self.assertEqual(
				captured.capturedSamples()[0].getRenderOptions(),
				GafferScene.Private.RendererAlgo.RenderOptions( standardOptions["out"] )
			)

		# Check that a capsule has the initial RenderOptions we expect.

		self.assertTrue( controller.updateRequired() )
		controller.update()
		assertExpectedRenderOptions()

		# Check that the capsule is updated when the RenderOptions change.

		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "default", "proxy" ] ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		assertExpectedRenderOptions()

		# Check that the capsule is not updated when the globals change
		# but the RenderOptions that the capsule uses aren't affected.

		capture = renderer.capturedObject( "/cube" )
		standardOptions["options"]["render:performanceMonitor"]["enabled"].setValue( True )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertTrue( renderer.capturedObject( "/cube" ).isSame( capture ) )

		# Change RenderOptions again, this time to the default, and check we
		# get another update.

		del capture
		standardOptions["options"]["render:includedPurposes"]["value"].setToDefault()
		self.assertTrue( controller.updateRequired() )
		controller.update()
		assertExpectedRenderOptions()

		# Remove `includedPurposes` option, so it's not in the globals. The
		# fallback is the same as the previous value, so we should get no
		# update.

		capture = renderer.capturedObject( "/cube" )
		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( False )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertTrue( renderer.capturedObject( "/cube" ).isSame( capture ) )

	def testNoUnnecessaryObjectUpdatesOnPurposeChange( self ) :

		cube = GafferScene.Cube()

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( cube["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 2 )

		# Check initial capture

		self.assertTrue( controller.updateRequired() )
		controller.update()
		capture = renderer.capturedObject( "/cube" )
		self.assertIsNotNone( capture )

		# Check that changing the purposes doesn't make an unnecessary edit for
		# the object. It was included before and it is still included, so we
		# want to reuse the old object.

		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( True )
		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "default", "proxy" ] ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertTrue( capture.isSame( renderer.capturedObject( "/cube" ) ) )

	class ExamplePointInstancer( GafferScene.SceneNode ) :

		def __init__( self, name = "ExamplePointInstancer" ) :

			GafferScene.SceneNode.__init__( self, name )

			self["numPoints"] = Gaffer.IntPlug( defaultValue = 2 )
			self["sphereRadius"] = Gaffer.FloatPlug( defaultValue = 1 )
			self["transform"] = Gaffer.TransformPlug()
			self["spherePrototypeTransform"] = Gaffer.TransformPlug()
			self["cubePrototypeAttribute"] = Gaffer.FloatPlug()

			self["objectToScene"] = GafferScene.ObjectToScene()
			self["objectToScene"]["transform"].setInput( self["transform"] )
			self["objectToScene"]["name"].setValue( "instancer" )

			self["expression"] = Gaffer.Expression()
			self["expression"].setExpression( inspect.cleandoc(
				"""
				import imath
				import IECore
				import IECoreScene
				numPoints = parent["numPoints"]
				pointInstancer = IECoreScene.PointInstancer( numPoints )
				pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( i ) for i in range( numPoints ) ] ) )
				pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ i % 2 for i in range( numPoints ) ] ) )
				pointInstancer.setPrototypes( IECore.StringVectorData( [ "./prototypes/sphere", "./prototypes/cube" ] ) )

				parent["objectToScene"]["object"] = pointInstancer
				"""
			) )

			self["sphere"] = GafferScene.Sphere()
			self["sphere"]["transform"].setInput( self["spherePrototypeTransform"] )
			self["sphere"]["radius"].setInput( self["sphereRadius"] )
			self["sphere"]["type"].setValue( self["sphere"].Type.Primitive )

			self["cube"] = GafferScene.Cube()

			self["cubeAttributes"] = GafferScene.CustomAttributes()
			self["cubeAttributes"]["in"].setInput( self["cube"]["out"] )
			self["cubeAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "user:test", IECore.FloatData( 0 ) ) )
			self["cubeAttributes"]["attributes"][0]["value"].setInput( self["cubePrototypeAttribute"] )

			self["prototypesGroup"] = GafferScene.Group()
			self["prototypesGroup"]["name"].setValue( "prototypes" )
			self["prototypesGroup"]["in"][0].setInput( self["sphere"]["out"] )
			self["prototypesGroup"]["in"][1].setInput( self["cubeAttributes"]["out"] )

			self["parent"] = GafferScene.Parent()
			self["parent"]["in"].setInput( self["objectToScene"]["out"] )
			self["parent"]["children"][0].setInput( self["prototypesGroup"]["out"] )
			self["parent"]["parent"].setValue( "/instancer" )

			self["out"].setInput( self["parent"]["out"] )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancer( self ) :

		pointInstancer = self.ExamplePointInstancer()

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( pointInstancer["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 100 )

		self.assertTrue( controller.updateRequired() )
		controller.update()

		self.assertIn( "/instancer", renderer.capturedObjectNames() )
		self.assertNotIn( "/instancer/prototypes", renderer.capturedObjectNames() )
		self.assertNotIn( "/instancer/prototypes/sphere", renderer.capturedObjectNames() )
		self.assertNotIn( "/instancer/prototypes/cube", renderer.capturedObjectNames() )

		with Gaffer.Context() as context :
			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			expectedInstancer = pointInstancer["out"]["object"].getValue()
			expectedInstancer = GafferScene.Private.PointInstancerAlgo.flatten(
				expectedInstancer, GafferScene.Private.RendererAlgo.RenderOptions( pointInstancer["out"] ), pointInstancer["out"]
			)

		capuredInstancer = renderer.capturedObject( "/instancer" )
		self.assertEqual( capuredInstancer.capturedSamples(), [ expectedInstancer ] )
		self.assertEqual( capuredInstancer.capturedSampleTimes(), [ 1 ] )

		self.assertEqual( len( capuredInstancer.capturedPointInstancerPrototypes() ), 2 )
		self.assertEqual( capuredInstancer.capturedPointInstancerPrototypes()[0].samples, [ pointInstancer["out"].object( "/instancer/prototypes/sphere" ) ] )
		self.assertEqual( capuredInstancer.capturedPointInstancerPrototypes()[0].times, [ 1 ] )
		self.assertEqual( capuredInstancer.capturedPointInstancerPrototypes()[1].samples, [ pointInstancer["out"].object( "/instancer/prototypes/cube" ) ] )
		self.assertEqual( capuredInstancer.capturedPointInstancerPrototypes()[1].times, [ 1 ] )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerPointCloudEdit( self ) :

		pointInstancer = self.ExamplePointInstancer()

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( pointInstancer["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 100 )

		self.assertTrue( controller.updateRequired() )
		controller.update()
		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedSamples()[0].numPoints, 2 )
		del capture

		pointInstancer["numPoints"].setValue( 4 )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedSamples()[0].numPoints, 4 )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerPrototypeEdit( self ) :

		pointInstancer = self.ExamplePointInstancer()

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( pointInstancer["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 100 )

		self.assertTrue( controller.updateRequired() )
		controller.update()
		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedPointInstancerPrototypes()[0].samples[0].radius(), 1 )
		del capture

		# Prototype object edit.

		pointInstancer["sphereRadius"].setValue( 2 )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedPointInstancerPrototypes()[0].samples[0].radius(), 2 )

		# Prototype transform edit.

		self.assertEqual( capture.capturedSamples()[0]["P"].data[0], imath.V3f( 0 ) )
		del capture

		pointInstancer["spherePrototypeTransform"]["translate"].setValue( imath.V3f( 1, 0, 0 ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedPointInstancerPrototypes()[0].samples[0].radius(), 2 )
		self.assertEqual( capture.capturedSamples()[0]["P"].data[0], imath.V3f( 1, 0, 0 ) )

		# Prototype attribute edit.

		self.assertEqual(
			capture.capturedPointInstancerPrototypes()[1].attributes.attributes()["user:test"],
			IECore.FloatData( 0 )
		)
		del capture

		pointInstancer["cubePrototypeAttribute"].setValue( 2.5 )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual(
			capture.capturedPointInstancerPrototypes()[1].attributes.attributes()["user:test"],
			IECore.FloatData( 2.5 )
		)

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerUnrelatedEdits( self ) :

		pointInstancer = self.ExamplePointInstancer()

		sphere = GafferScene.Sphere()
		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancer["out"] )
		parent["children"][0].setInput( sphere["out"] )
		parent["parent"].setValue( "/" )

		customOptions = GafferScene.CustomOptions()
		customOptions["options"].addChild( Gaffer.NameValuePlug( "user:test", 10 ) )
		customOptions["in"].setInput( parent["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( customOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 100 )

		self.assertTrue( controller.updateRequired() )
		controller.update()
		capture = renderer.capturedObject( "/instancer" )
		self.assertEqual( capture.capturedPointInstancerPrototypes()[0].samples[0].radius(), 1 )

		# Sphere has nothing to do with `/instancer`, so editing it should
		# not invalidate the captured instancer, no matter how many times we
		# do it.

		for i in range( 0, 5 ) :
			sphere["radius"].setValue( 10 + i )
			self.assertTrue( controller.updateRequired() )
			controller.update()
			self.assertTrue( renderer.capturedObject( "/instancer" ).isSame( capture ) )

		# Likewise, the custom option should not cause invalidation.

		customOptions["options"][0]["value"].setValue( 20 )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		self.assertTrue( renderer.capturedObject( "/instancer" ).isSame( capture ) )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerPurposeEdit( self ) :

		pointInstancer = self.ExamplePointInstancer()

		cubeFilter = GafferScene.PathFilter()
		cubeFilter["paths"].setValue( IECore.StringVectorData( [ "/instancer/prototypes/cube" ] ) )

		cubeAttributes = GafferScene.CustomAttributes()
		cubeAttributes["in"].setInput( pointInstancer["out"] )
		cubeAttributes["filter"].setInput( cubeFilter["out"] )
		cubeAttributes["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "proxy" ) )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( cubeAttributes["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 3 )

		# The cube prototype's `proxy` purpose isn't included by default,
		# so it should be omitted.

		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/instancer" ).capturedSamples()[0].numPoints, 1 )

		# Including `proxy` should bring it back.

		standardOptions["options"]["render:includedPurposes"]["enabled"].setValue( True )
		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "default", "proxy" ] ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/instancer" ).capturedSamples()[0].numPoints, 2 )

		# Excluding it again should remove it.

		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "default", "render" ] ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertEqual( renderer.capturedObject( "/instancer" ).capturedSamples()[0].numPoints, 1 )

		# Setting only the `guide` purpose should remove the instancer entirely.

		standardOptions["options"]["render:includedPurposes"]["value"].setValue( IECore.StringVectorData( [ "guide" ] ) )
		self.assertTrue( controller.updateRequired() )
		controller.update()
		self.assertIsNone( renderer.capturedObject( "/instancer" ) )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPointInstancerDeformationBlurEdit( self ) :

		frame = GafferTest.FrameNode()

		pointInstancer = self.ExamplePointInstancer()
		pointInstancer["sphereRadius"].setInput( frame["output"] )

		standardOptions = GafferScene.StandardOptions()
		standardOptions["in"].setInput( pointInstancer["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( standardOptions["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 3 )

		self.assertTrue( controller.updateRequired() )
		controller.update()

		prototype = renderer.capturedObject( "/instancer" ).capturedPointInstancerPrototypes()[0]
		self.assertEqual( [ s.radius() for s in prototype.samples ], [ 1 ] )
		self.assertEqual( prototype.times, [ 1 ] )

		# Turning on deformation blur should give us multiple prototype samples.

		standardOptions["options"]["render:deformationBlur"]["enabled"].setValue( True )
		standardOptions["options"]["render:deformationBlur"]["value"].setValue( True )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		prototype = renderer.capturedObject( "/instancer" ).capturedPointInstancerPrototypes()[0]
		self.assertEqual( [ s.radius() for s in prototype.samples ], [ 0.75, 1.25 ] )
		self.assertEqual( prototype.times, [ 0.75, 1.25 ] )

		# Turning it off again should return to a single sample.

		standardOptions["options"]["render:deformationBlur"]["value"].setValue( False )
		self.assertTrue( controller.updateRequired() )
		controller.update()

		prototype = renderer.capturedObject( "/instancer" ).capturedPointInstancerPrototypes()[0]
		self.assertEqual( [ s.radius() for s in prototype.samples ], [ 1 ] )
		self.assertEqual( prototype.times, [ 1 ] )

	def testBackgroundUpdateCancellationDependencies( self ) :

		script = Gaffer.ScriptNode()

		script["upstream"] = GafferTest.AddNode()
		script["sphere"] = GafferScene.Sphere()
		script["sphere"]["radius"].setInput( script["upstream"]["sum"] )

		script["expression"] = Gaffer.Expression()
		script["expression"].setExpression( inspect.cleandoc(
			"""
			import time
			import IECore
			for i in range( 1000 ) :
				IECore.Canceller.check( context.canceller() )
				time.sleep( 0.01 )
			parent["upstream"]["op1"] = 1
			"""
		) )

		script["unrelated"] = GafferTest.AddNode()
		script["downstream"] = GafferScene.StandardOptions()
		script["downstream"]["in"].setInput( script["sphere"]["out"] )

		renderer = GafferScene.Private.IECoreScenePreview.CapturingRenderer()
		controller = GafferScene.RenderController( script["sphere"]["out"], Gaffer.Context(), renderer )
		controller.setMinimumExpansionDepth( 1 )

		Status = Gaffer.BackgroundTask.Status

		# Value edits that don't affect the scene shouldn't cancel the update.

		task = controller.updateInBackground()
		script["unrelated"]["op1"].setValue( 1 )
		self.assertIn( task.status(), { Status.Pending, Status.Running } )

		script["downstream"]["options"]["render:deformationBlur"]["enabled"].setValue( True )
		self.assertIn( task.status(), { Status.Pending, Status.Running } )

		# Value edits that do affect the scene will cancel.

		script["sphere"]["name"].setValue( "ball" )
		self.assertEqual( task.status(), Status.Cancelled )

		task = controller.updateInBackground()
		self.assertIn( task.status(), { Status.Pending, Status.Running } )
		script["upstream"]["op2"].setValue( 2 )
		self.assertEqual( task.status(), Status.Cancelled )

		# Other unrelated edits still cancel.

		task = controller.updateInBackground()
		self.assertIn( task.status(), { Status.Pending, Status.Running } )
		script["unrelated2"] = GafferTest.AddNode()
		self.assertEqual( task.status(), Status.Cancelled )

		task = controller.updateInBackground()
		self.assertIn( task.status(), { Status.Pending, Status.Running } )
		script["unrelated2"]["op2"].setInput( script["sphere"]["radius"] )
		self.assertEqual( task.status(), Status.Cancelled )
