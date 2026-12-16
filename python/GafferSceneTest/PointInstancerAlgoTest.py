##########################################################################
#
#  Copyright (c) 2026, Cinesite VFX Ltd. All rights reserved.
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
import math
import random

import imath

import IECore
import IECoreScene

import Gaffer
import GafferTest
import GafferScene
import GafferSceneTest

class PointInstancerAlgoTest( GafferSceneTest.SceneTestCase ) :

	class PrototypeGroup( GafferScene.SceneNode ) :

		def __init__( self, name = "PrototypeGroup" ) :

			GafferScene.SceneNode.__init__( self, name )

			self["name"] = Gaffer.StringPlug( defaultValue = "prototype" )
			self["transform"] = Gaffer.TransformPlug()
			self["sphereEnabled"] = Gaffer.BoolPlug( defaultValue = True )
			self["sphereVisible"] = Gaffer.BoolPlug( defaultValue = True )
			self["sphereTransform"] = Gaffer.TransformPlug()
			self["spherePurpose"] = Gaffer.StringPlug()
			self["cubeEnabled"] = Gaffer.BoolPlug( defaultValue = True )
			self["cubeTransform"] = Gaffer.TransformPlug()
			self["cubeDimensions"] = Gaffer.V3fPlug( defaultValue = imath.V3f( 1 ) )
			self["cubePurpose"] = Gaffer.StringPlug()
			self["planeEnabled"] = Gaffer.BoolPlug( defaultValue = True )
			self["planeTransform"] = Gaffer.TransformPlug()

			self["__sphere"] = GafferScene.Sphere()
			self["__sphere"]["enabled"].setInput( self["sphereEnabled"] )
			self["__sphere"]["transform"].setInput( self["sphereTransform"] )

			self["__sphereAttributes"] = GafferScene.CustomAttributes()
			self["__sphereAttributes"]["in"].setInput( self["__sphere"]["out"] )
			self["__sphereAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "", defaultEnabled = True ) )
			self["__sphereAttributes"]["attributes"][0]["enabled"].setInput( self["spherePurpose" ] )
			self["__sphereAttributes"]["attributes"][0]["value"].setInput( self["spherePurpose" ] )
			self["__sphereAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "scene:visible", True ) )
			self["__sphereAttributes"]["attributes"][1]["value"].setInput( self["sphereVisible"] )

			self["__cube"] = GafferScene.Cube()
			self["__cube"]["enabled"].setInput( self["cubeEnabled"] )
			self["__cube"]["transform"].setInput( self["cubeTransform"] )
			self["__cube"]["dimensions"].setInput( self["cubeDimensions"] )

			self["__plane"] = GafferScene.Plane()
			self["__plane"]["enabled"].setInput( self["planeEnabled"] )
			self["__plane"]["transform"].setInput( self["planeTransform"] )

			self["__group"] = GafferScene.Group()
			self["__group"]["name"].setInput( self["name"] )
			self["__group"]["transform"].setInput( self["transform"] )
			self["__group"]["in"][0].setInput( self["__sphereAttributes"]["out"] )
			self["__group"]["in"][1].setInput( self["__cube"]["out"] )
			self["__group"]["in"][2].setInput( self["__plane"]["out"] )

			self["out"].setInput( self["__group"]["out"] )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPrototypesHash( self ) :

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )

		prototypeNodes = []
		prototypeRoots = []
		for i in range( 0, 100 ) :

			prototype = self.PrototypeGroup()
			prototype["name"].setValue( f"prototype{i}" )
			prototypeNodes.append( prototype )

			prototypeGroup["in"][i].setInput( prototype["out"] )
			prototypeRoots.append( f"prototypes/prototype{i}" )

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPrototypes( IECore.StringVectorData( prototypeRoots ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		hashes = set()
		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			# 100 unique transform edits gives 100 unique hashes.

			for i in range( 0, 100 ) :
				prototypeNodes[i]["sphereTransform"]["translate"].setValue( imath.V3f( i, 0, 0 ) )
				hashes.add( GafferScene.Private.PointInstancerAlgo.prototypesHash( parent["out"] ) )

			self.assertEqual( len( hashes ), 100 )

			# 100 unique object edits gives 100 unique hashes.

			for i in range( 0, 100 ) :
				prototypeNodes[i]["cubeDimensions"]["x"].setValue( 2 + i )
				hashes.add( GafferScene.Private.PointInstancerAlgo.prototypesHash( parent["out"] ) )

			self.assertEqual( len( hashes ), 200 )

			# Attribute edit also affects the hash.

			prototypeNodes[0]["spherePurpose"].setValue( "proxy" )
			self.assertNotIn( GafferScene.Private.PointInstancerAlgo.prototypesHash( parent["out"] ), hashes )

			# Hash is stable from run to run.

			h = GafferScene.Private.PointInstancerAlgo.prototypesHash( parent["out"] )
			for i in range( 1, 100 ) :
				self.assertEqual( GafferScene.Private.PointInstancerAlgo.prototypesHash( parent["out"] ), h )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPrototypesHashWithoutPointInstancer( self ) :

		plane = GafferScene.Plane()

		with Gaffer.Context() as context :
			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
			self.assertEqual( GafferScene.Private.PointInstancerAlgo.prototypesHash( plane["out"] ), IECore.MurmurHash() )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPrototypesHashWithoutPrototypes( self ) :

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		with Gaffer.Context() as context :
			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			self.assertEqual( GafferScene.Private.PointInstancerAlgo.prototypesHash( pointInstancerNode["out"] ), IECore.MurmurHash() )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testPrototypesHashWithMissingPrototype( self ) :

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/missing" ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		with Gaffer.Context() as context :
			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			# Missing prototypes are just ignored at this stage. They'll be reported
			# properly by `flatten()`.
			self.assertEqual( GafferScene.Private.PointInstancerAlgo.prototypesHash( pointInstancerNode["out"] ), IECore.MurmurHash() )

	def naiveExpand( self, pointInstancer, scenePlug, path, renderOptions, alreadyFlattened ):
		# A Python implementation of a maximally simple ( and very inefficient ) expansion/flattening,
		# which fully baked primvars into attributes at each instancer.
		# The optimized expansion by flatten() should give the same results, but much faster.

		result = []
		NaiveResult = collections.namedtuple( "NaiveResult", [ "prototype", "matrix", "attributes" ] )

		def recursiveChildren( scenePath, result ) :

			a = scenePlug.fullAttributes( scenePath )
			if not a.get( "scene:visible", True ).value:
				return

			o = scenePlug.object( scenePath )
			if renderOptions.purposeIncluded( a ):
				result.append( ( scenePath, o ) )

			if isinstance( o, IECoreScene.PointInstancer ):
				return

			childNames = scenePlug.childNames( scenePath, _copy = False )

			for childName in childNames :

				childPath = IECore.InternedStringVectorData( scenePath )
				childPath.append( childName )

				recursiveChildren( childPath, result )


		visibilityQuery = IECoreScene.PointInstancer.VisibilityQuery( pointInstancer )
		for i in range( len( pointInstancer.getPosition() ) ):
			scale = imath.M44f()
			translate = imath.M44f()
			translate.setTranslation( pointInstancer.getPosition()[i] )
			rotate = imath.M44f()
			if pointInstancer.getScale():
				scale.setScale( pointInstancer.getScale()[i] )
			if pointInstancer.getOrientation():
				rotate = pointInstancer.getOrientation()[i].toMatrix44()
			m = scale * rotate * translate

			protoIndex = pointInstancer.getPrototypeIndex()[i]
			if not (
				protoIndex >= 0 and protoIndex < len( pointInstancer.getPrototypes() ) and
				visibilityQuery.visible( i )
			):
				continue

			prototype = pointInstancer.getPrototypes()[ protoIndex ]
			if prototype[0] != "/":
				prototype = path + "/" + prototype

			attributes = {}
			for attrName, primVar in pointInstancer.instanceAttributes().items():
				attributes[attrName] = primVar.expandedData()[i]

			if alreadyFlattened:
				prototypePaths = [ ( prototype, scenePlug.object( prototype ) ) ]

				if not isinstance( scenePlug.object( prototype ), IECore.NullObject ):
					result.append( NaiveResult( GafferScene.ScenePlug.pathToString( prototype ), m, attributes ))
			else:
				parentPath = GafferScene.ScenePlug.stringToPath( prototype )
				parentPath.resize( parentPath.size() - 1 )
				parentInverseTransform = scenePlug.fullTransform( parentPath ).inverse()
				prototypePaths = []
				recursiveChildren( GafferScene.ScenePlug.stringToPath( prototype ), prototypePaths )
				for proto, protoObj in prototypePaths:
					protoTransform = scenePlug.fullTransform( proto ) * parentInverseTransform

					protoStr = GafferScene.ScenePlug.pathToString( proto )
					if isinstance( protoObj, IECore.NullObject ):
						pass
					elif isinstance( protoObj, IECoreScene.PointInstancer ):
						nested = self.naiveExpand( protoObj, scenePlug, protoStr, renderOptions, False )
						for j in nested:
							result.append( NaiveResult(
								j.prototype,
								j.matrix * protoTransform * m,
								{ **attributes, **j.attributes }
							))
					else:
						result.append( NaiveResult( protoStr, protoTransform * m, attributes ))

		return result

	# Assert that flatten() on the provided scene produces the same result as our naive Python implementation
	def assertMatchesNaiveFlatten( self, scenePlug, path, renderOptions = GafferScene.Private.RendererAlgo.RenderOptions() ):
		pointInstancer = scenePlug.object( path )

		with Gaffer.Context() as context :
			context["scene:path"] = GafferScene.ScenePlug.stringToPath( path )
			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, renderOptions, scenePlug
			)

		result = sum( [ self.naiveExpand( f, scenePlug, path, renderOptions, True ) for f in flattened.values() ], [] )

		expectedResult = self.naiveExpand( pointInstancer, scenePlug, path, renderOptions, False )
		self.assertEqual( len( result ), len( expectedResult ) )

		positions = IECore.V3fVectorData( [ i.matrix.translation() for i in result ] )
		lookupByPosition = IECore.V3fTree( positions )

		for i in range( len( positions ) ):
			# We force the positions of all our test data to be unique - if this fails, it isn't a bug
			# PointInstancerAlgo, but it means our test data is set up wrong so that this test can't run
			# correctly
			self.assertEqual( lookupByPosition.nearestNeighbour( positions[i] ), i )

		for expected in expectedResult:
			nearest = result[ lookupByPosition.nearestNeighbour( expected.matrix.translation() ) ]

			self.assertEqual( nearest.prototype, expected.prototype )
			if not nearest.matrix.equalWithAbsError( expected.matrix, 0.00001 ):
				# If equalWithRelError fails, throw an error that shows the difference
				self.assertEqual( nearest.matrix, expected.matrix )
			self.assertEqual( nearest.attributes, expected.attributes )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlatten( self ) :

		prototype1 = self.PrototypeGroup()
		prototype1["name"].setValue( "prototype1" )
		prototype1["planeTransform"]["translate"].setValue( imath.V3f( 1, 0, 0 ) )
		prototype1["sphereTransform"]["translate"].setValue( imath.V3f( 2, 0, 0 ) )
		prototype2 = self.PrototypeGroup()
		prototype2["name"].setValue( "prototype2" )
		prototype2["planeEnabled"].setValue( False )
		prototype2["sphereTransform"]["translate"].setValue( imath.V3f( 2, 0, 0 ) )

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype1["out"] )
		prototypeGroup["in"][1].setInput( prototype2["out"] )

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ), imath.V3f( 1, 0, 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 1 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/prototype1", "prototypes/prototype2" ] ) )
		pointInstancer["intPrimitiveVariable"] = IECoreScene.PrimitiveVariable(
			IECoreScene.PrimitiveVariable.Interpolation.Vertex,
			IECore.IntVectorData( [ 1, 2 ] )
		)
		pointInstancer["stringPrimitiveVariable"] = IECoreScene.PrimitiveVariable(
			IECoreScene.PrimitiveVariable.Interpolation.Vertex,
			IECore.StringVectorData( [ "apple", "pear" ] )
		)
		pointInstancer["v3fPrimitiveVariable"] = IECoreScene.PrimitiveVariable(
			IECoreScene.PrimitiveVariable.Interpolation.Vertex,
			IECore.V3fVectorData( [ imath.V3f( 0 ), imath.V3f( 1 ) ], IECore.GeometricData.Interpretation.Normal )
		)

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 5 )
			self.assertEqual(
				list( flattened["prototypeRoots"].data ),
				[
					"/instancer/prototypes/prototype1/cube",
					"/instancer/prototypes/prototype1/plane",
					"/instancer/prototypes/prototype1/sphere",
					"/instancer/prototypes/prototype2/cube",
					"/instancer/prototypes/prototype2/sphere",
				]
			)

			self.assertEqual(
				list( flattened.getPosition() ),
				[
					imath.V3f( 1, 2, 3 ),
					imath.V3f( 2, 2, 3 ),
					imath.V3f( 3, 2, 3 ),
					imath.V3f( 1, 0, 0 ),
					imath.V3f( 3, 0, 0 ),
				]
			)

			self.assertFalse( flattened.getID() )

			self.assertEqual( flattened["intPrimitiveVariable"].data, IECore.IntVectorData( [ 1, 1, 1, 2, 2 ] ) )
			self.assertEqual( flattened["stringPrimitiveVariable"].data, IECore.StringVectorData( [ "apple", "apple", "apple", "pear", "pear" ] ) )
			self.assertEqual(
				flattened["v3fPrimitiveVariable"].data,
				IECore.V3fVectorData( [ imath.V3f( 0 ), imath.V3f( 0 ), imath.V3f( 0 ), imath.V3f( 1 ), imath.V3f( 1 ) ], IECore.GeometricData.Interpretation.Normal )
			)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenIncludesRootTransform( self ) :

		prototype = self.PrototypeGroup()
		prototype["transform"]["scale"].setValue( imath.V3f( 2, 3, 4 ) )
		prototype["sphereTransform"]["translate"].setValue( imath.V3f( 1, 0, 0 ) )
		prototype["cubeEnabled"].setValue( False )
		prototype["planeEnabled"].setValue( False )

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0 ), imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototype" ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototype["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )
			self.assertEqual( flattened.numPoints, 2 )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )

			query = IECoreScene.PointInstancer.TransformQuery( flattened )
			for i, point in enumerate( pointInstancer.getPosition() ) :
				self.assertEqual(
					query.transform( i ),
					# Strictly speaking we want the relative transform from `instancer`
					# to `sphere`, but since we know `instancer` has an identify transform
					# we can use the handy `fullTransform()` method instead.
					parent["out"].fullTransform( "/instancer/prototype/sphere" ) * imath.M44f().translate( point )
				)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenFilteredByPurpose( self ) :

		prototype = self.PrototypeGroup()

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ), imath.V3f( 1, 0, 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototype" ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototype["out"] )
		parent["parent"].setValue( "/instancer" )

		for spherePurpose in ( "proxy", "render" ) :

			with self.subTest( spherePurpose = spherePurpose ) :

				prototype["spherePurpose"].setValue( spherePurpose )

				with Gaffer.Context() as context :

					context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
					pointInstancer = parent["out"]["object"].getValue()
					options = GafferScene.Private.RendererAlgo.RenderOptions()
					options.includedPurposes = IECore.StringVectorData( [ "proxy" ] )
					flattened = GafferScene.Private.PointInstancerAlgo.flatten(
						pointInstancer, options, parent["out"]
					)

					if spherePurpose == "proxy" :
						self.assertTrue( isinstance( next( iter( flattened.values() ) ), IECoreScene.PointInstancer ) )
						self.assertTrue( next( iter( flattened.values() ) ).arePrimitiveVariablesValid() )

						self.assertEqual( next( iter( flattened.values() ) ).numPoints, 2 )
						self.assertEqual(
							list( next( iter( flattened.values() ) ).getPrototypes() ),
							[
								"/instancer/prototype/sphere",
							]
						)
						self.assertEqual(
							list( next( iter( flattened.values() ) ).getPosition() ),
							[
								imath.V3f( 1, 2, 3 ),
								imath.V3f( 1, 0, 0 ),
							]
						)
					else :
						self.assertEqual( len( flattened ), 0 )

					self.assertMatchesNaiveFlatten( parent["out"], "/instancer", options )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenFilteredByVisibility( self ) :

		prototype = GafferScene.Sphere()

		pointInstancer = IECoreScene.PointInstancer( 20 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( i ) for i in range( 0, 20 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] * 20 ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "sphere" ] ) )
		pointInstancer.setInvisibleIDs( IECore.Int64VectorData( range( 0, 20, 2 ) ) )
		self.assertTrue( pointInstancer.arePrimitiveVariablesValid() )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototype["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )

			self.assertEqual( flattened.numPoints, 10 )
			self.assertEqual( list( flattened.getPosition() ), [ imath.V3f( i ) for i in range( 1, 20, 2 ) ] )

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenFilteredByPrototypeVisibility( self ) :

		prototype = self.PrototypeGroup()
		prototype["sphereVisible"].setValue( False )
		prototype["planeTransform"]["translate"].setValue( imath.V3f( 1, 0, 0 ) )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototype" ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototype["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )

			self.assertEqual( flattened.numPoints, 2 )
			self.assertEqual( list( flattened.getPosition() ), [ imath.V3f( 0 ), imath.V3f( 1, 0, 0 ) ] )
			self.assertEqual( list( flattened.getPrototypeIndex() ), [ 0, 1 ] )
			self.assertEqual(
				list( flattened.getPrototypes() ),
				[ "/instancer/prototype/cube", "/instancer/prototype/plane" ]
			)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithMissingPrototype( self ) :

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/missing" ] ) )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = pointInstancerNode["out"]["object"].getValue()
			with IECore.CapturingMessageHandler() as mh :
				flattened = GafferScene.Private.PointInstancerAlgo.flatten(
					pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions( pointInstancerNode["out"] ), pointInstancerNode["out"]
				)

			self.assertEqual( flattened, {} )

			self.assertEqual( len( mh.messages ), 1 )
			self.assertEqual( mh.messages[0].level, IECore.Msg.Level.Warning )
			self.assertEqual( mh.messages[0].message, "Prototype `/instancer/prototypes/missing` does not exist for instancer `/instancer`." )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithPrimitivePrototype( self ) :

		prototype = GafferScene.Sphere()

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype["out"] )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/sphere" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 1 )
			self.assertEqual(
				list( flattened["prototypeRoots"].data ),
				[ "/instancer/prototypes/sphere" ]
			)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithOutOfRangePrototypeIndex( self ) :

		prototype = GafferScene.Sphere()

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype["out"] )

		pointInstancer = IECoreScene.PointInstancer( 3 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( x ) for x in range( 0, 3 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/sphere" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ -1, 0, 1 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 1 )
			self.assertEqual(
				list( flattened["prototypeRoots"].data ),
				[ "/instancer/prototypes/sphere" ]
			)

			self.assertEqual(
				list( flattened.getPosition() ),
				[ imath.V3f( 1 ) ]
			)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithoutPrototypes( self ) :

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 0 ) ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = pointInstancerNode["out"]["object"].getValue()

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), pointInstancerNode["out"]
			)

			self.assertEqual( flattened, {} )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenIDs( self ) :

		prototype = self.PrototypeGroup()
		prototype["planeTransform"]["translate"].setValue( imath.V3f( 1, 0, 0 ) )
		prototype["sphereTransform"]["translate"].setValue( imath.V3f( 2, 0, 0 ) )

		pointInstancer = IECoreScene.PointInstancer( 2 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ), imath.V3f( 1, 0, 0 ) ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0 ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototype" ] ) )
		pointInstancer.setID( IECore.Int64VectorData( [ 102, 56 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototype["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertEqual(
				list( flattened.getID() ),
				[ 102, 102, 102, 56, 56, 56 ]
			)

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithZeroPointScale( self ) :

		prototype = GafferScene.Sphere()

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype["out"] )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setScale( IECore.V3fVectorData( [ imath.V3f( 0 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/sphere" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 1 )
			self.assertEqual( list( flattened.getPosition() ), [ imath.V3f( 1, 2, 3 ) ] )
			self.assertEqual( list( flattened.getScale() ), [ imath.V3f( 0 ) ] )

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithZeroPrototypeScale( self ) :

		prototype = GafferScene.Sphere()
		prototype["transform"]["scale"].setValue( imath.V3f( 0 ) )

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype["out"] )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/sphere" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 1 )
			self.assertEqual( list( flattened.getPosition() ), [ imath.V3f( 1, 2, 3 ) ] )
			self.assertEqual( list( flattened.getScale() ), [ imath.V3f( 0 ) ] )

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithZeroScaleInOneDimension( self ) :

		# A single degenerate axis shouldn't stop us extracting the
		# non-zero scale from the other two axes, or produce garbage
		# orientations.

		prototype = GafferScene.Sphere()
		prototype["transform"]["rotate"].setValue( imath.V3f( 0, 0, 90 ) )

		prototypeGroup = GafferScene.Group()
		prototypeGroup["name"].setValue( "prototypes" )
		prototypeGroup["in"][0].setInput( prototype["out"] )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setScale( IECore.V3fVectorData( [ imath.V3f( 0, 2, 3 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "prototypes/sphere" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( prototypeGroup["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			pointInstancer = parent["out"]["object"].getValue()
			self.assertEqual( pointInstancer, pointInstancerNode["object"].getValue() )

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), parent["out"]
			).values() ) )

			self.assertTrue( isinstance( flattened, IECoreScene.PointInstancer ) )
			self.assertTrue( flattened.arePrimitiveVariablesValid() )
			self.assertEqual( flattened.numPoints, 1 )
			self.assertEqual( list( flattened.getPosition() ), [ imath.V3f( 1, 2, 3 ) ] )

			scale = flattened.getScale()[0]
			self.assertEqual( sorted( [ scale.x, scale.y, scale.z ] ), [ 0, 2, 3 ] )

			# The prototype's 90 degree rotation about Z should have survived
			# intact, rather than being corrupted by the zero-scaled axis.
			expectedOrientation = imath.Quatf().setAxisAngle( imath.V3f( 0, 0, 1 ), math.radians( 90 ) )
			self.assertEqualWithAbsError( flattened.getOrientation()[0], expectedOrientation, 0.00001 )

		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenWithMorePrototypesThanWorkerConcurrency( self ) :

		# Exercises a deadlock that was possible when the number of
		# prototypes to flatten was greater than the available concurrency.
		# If the test runs to completion then we are happy.

		prototype = GafferScene.SceneReader()
		prototype["fileName"].setValue( "${GAFFER_ROOT}/resources/gafferBot/caches/gafferBot.scc" )

		numMeshesInPrototype = GafferScene.SceneAlgo.findAll(
			prototype["out"], lambda scene, path : isinstance( scene.object( path ), IECoreScene.MeshPrimitive )
		).size()

		prototypeFilter = GafferScene.PathFilter()
		prototypeFilter["paths"].setValue( IECore.StringVectorData( [ "/GAFFERBOT" ] ) )

		numPrototypes = 1000
		self.assertGreater( numPrototypes, IECore.hardwareConcurrency() )

		prototypes = GafferScene.Duplicate()
		prototypes["in"].setInput( prototype["out"] )
		prototypes["filter"].setInput( prototypeFilter["out"] )
		prototypes["copies"].setValue( numPrototypes - 1 )

		sphere = GafferScene.Sphere()

		sphereFilter = GafferScene.PathFilter()
		sphereFilter["paths"].setValue( IECore.StringVectorData( [ "/sphere" ] ) )

		# Note : We're not actually assigning all the prototypes to points here, but
		# our final assertion checks that `flatten()` has flattened all prototypes
		# regardless. If `flatten()` got smarter and only processed the prototypes
		# that are referenced, then we'd have to update the test.

		instancer = GafferScene.PointInstancer()
		instancer["in"].setInput( sphere["out"] )
		instancer["filter"].setInput( sphereFilter["out"] )
		instancer["prototypes"].setInput( prototypes["out"] )
		instancer["prototypesList"].setValue( IECore.StringVectorData( [ f"/{x}" for x in prototypes["out"].childNames( "/" ) ] ) )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/sphere" )
			pointInstancer = instancer["out"]["object"].getValue()

			flattened = next( iter( GafferScene.Private.PointInstancerAlgo.flatten(
				pointInstancer, GafferScene.Private.RendererAlgo.RenderOptions(), instancer["out"]
			).values() ) )

			self.assertEqual(
				len( flattened.getPrototypes() ), numPrototypes * numMeshesInPrototype
			)


	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenSimpleNestedInstancer( self ) :

		pointsCube = GafferScene.Cube()
		leafCube = GafferScene.Cube()
		leafCube["dimensions"].setValue( imath.V3f( 0.5 ) )

		cubeFilter = GafferScene.PathFilter()
		cubeFilter["paths"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

		innerPointInstancer = GafferScene.PointInstancer()
		innerPointInstancer["in"].setInput( pointsCube["out"] )
		innerPointInstancer["filter"].setInput( cubeFilter["out"] )
		innerPointInstancer["prototypes"].setInput( leafCube["out"] )
		innerPointInstancer["out"].setInput( innerPointInstancer["BoxOut"]["__out"] )
		innerPointInstancer["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

		planeWithID = IECoreScene.MeshPrimitive.createPlane( imath.Box2f( imath.V2f( -1 ), imath.V2f( 1 ) ) )
		planeWithID["instanceId"] = IECoreScene.PrimitiveVariable(
			IECoreScene.PrimitiveVariable.Interpolation.Vertex, IECore.Int64VectorData( [ 0, 1, 2, 3 ] )
		)

		planeWithIDNode = GafferScene.ObjectToScene()
		planeWithIDNode["object"].setValue( planeWithID )
		planeWithIDNode["name"].setValue( "plane" )

		planeFilter = GafferScene.PathFilter()
		planeFilter["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )
		outerPointInstancer = GafferScene.PointInstancer()
		outerPointInstancer["in"].setInput( planeWithIDNode["out"] )
		outerPointInstancer["filter"].setInput( planeFilter["out"] )
		outerPointInstancer["prototypes"].setInput( innerPointInstancer["out"] )
		outerPointInstancer["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				outerPointInstancer["out"].object( "/plane" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				outerPointInstancer["out"]
			)


		self.assertEqual( len( flattened ), 1 )
		self.assertEqual( next( iter( flattened.values() ) ).numPoints, 32 )
		self.assertEqual( list( next( iter( flattened.values() ) ).getPosition() ), [ imath.V3f( top[0], top[1], 0 ) + c for top in [(-1,-1), (1,-1), (-1,1), ( 1, 1 )] for c in pointsCube["out"].object( "/cube" )["P"].data ] )
		self.assertEqual( list( next( iter( flattened.values() ) ).getID() ), sum( [ [i]*8 for i in range( 4 ) ], [] ) )

		self.assertMatchesNaiveFlatten( outerPointInstancer["out"], "/plane" )

	class ComplexNestedInstancer( GafferScene.SceneNode ) :

		def __init__( self, name = "ComplexNestedInstancer" ) :
			# Set up a hierararchy of instancers which will allow us to have primvars being combined in
			# different ways at different levels

			GafferScene.SceneNode.__init__( self, name )

			self["tripleNestedInnerPoints"] = GafferScene.Sphere()
			self["tripleNestedInnerPoints"]["radius"].setValue( 0.36 )
			self["tripleNestedInnerPoints"]["divisions"].setValue( imath.V2i( 3, 6 ) )

			self["tripleNestedInnerFilter"] = GafferScene.PathFilter()
			self["tripleNestedInnerFilter"]["paths"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

			self["tripleNestedInnerShuffle"] = GafferScene.ShufflePrimitiveVariables()
			self["tripleNestedInnerShuffle"]["in"].setInput( self["tripleNestedInnerPoints"]["out"] )
			self["tripleNestedInnerShuffle"]["filter"].setInput( self["tripleNestedInnerFilter"]["out"] )
			self["tripleNestedInnerShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "P", "testVarA" ) )
			self["tripleNestedInnerShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "uv", "testVarB" ) )

			self["tripleNestedInnerResample"] = GafferScene.ResamplePrimitiveVariables()
			self["tripleNestedInnerResample"]["in"].setInput( self["tripleNestedInnerShuffle"]["out"] )
			self["tripleNestedInnerResample"]["filter"].setInput( self["tripleNestedInnerFilter"]["out"] )
			self["tripleNestedInnerResample"]["names"].setValue( 'testVarB' )

			self["tripleNestedInnerPrototype"] = GafferScene.Sphere()
			self["tripleNestedInnerPrototype"]["radius"].setValue( 0.1 )

			self["tripleNestedInnerInstancer"] = GafferScene.PointInstancer()
			self["tripleNestedInnerInstancer"]["in"].setInput( self["tripleNestedInnerResample"]["out"] )
			self["tripleNestedInnerInstancer"]["filter"].setInput( self["tripleNestedInnerFilter"]["out"] )
			self["tripleNestedInnerInstancer"]["prototypes"].setInput( self["tripleNestedInnerPrototype"]["out"] )
			self["tripleNestedInnerInstancer"]["out"].setInput( self["tripleNestedInnerInstancer"]["BoxOut"]["__out"] )
			self["tripleNestedInnerInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [ '/sphere' ] ) )

			self["tripleNestedMiddlePoints"] = GafferScene.Cube()
			self["tripleNestedMiddlePoints"]["transform"]["translate"].setValue( imath.V3f( 0, 1.65, 0 ) )
			self["tripleNestedMiddleFilter"] = GafferScene.PathFilter()

			self["tripleNestedMiddleShuffle"] = GafferScene.ShufflePrimitiveVariables()
			self["tripleNestedMiddleShuffle"]["in"].setInput( self["tripleNestedMiddlePoints"]["out"] )
			self["tripleNestedMiddleShuffle"]["filter"].setInput( self["tripleNestedMiddleFilter"]["out"] )
			self["tripleNestedMiddleShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "P", "testVarA" ) )
			self["tripleNestedMiddleShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "uv", "testVarB" ) )

			self["tripleNestedMiddleResample"] = GafferScene.ResamplePrimitiveVariables()
			self["tripleNestedMiddleResample"]["in"].setInput( self["tripleNestedMiddleShuffle"]["out"] )
			self["tripleNestedMiddleResample"]["filter"].setInput( self["tripleNestedMiddleFilter"]["out"] )
			self["tripleNestedMiddleResample"]["names"].setValue( 'testVarB' )

			self["tripleNestedMiddlePrototype"] = GafferScene.Cube()
			self["tripleNestedMiddlePrototype"]["dimensions"].setValue( imath.V3f( 0.5 ) )
			self["tripleNestedMiddleFilter"]["paths"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

			self["tripleNestedMiddlePrototypeParent"] = GafferScene.Parent()
			self["tripleNestedMiddlePrototypeParent"]["in"].setInput( self["tripleNestedMiddlePrototype"]["out"] )
			self["tripleNestedMiddlePrototypeParent"]["parent"].setValue( '/cube' )
			self["tripleNestedMiddlePrototypeParent"]["children"][0].setInput( self["tripleNestedInnerInstancer"]["out"] )

			self["tripleNestedMiddleInstancer"] = GafferScene.PointInstancer()
			self["tripleNestedMiddleInstancer"]["in"].setInput( self["tripleNestedMiddleResample"]["out"] )
			self["tripleNestedMiddleInstancer"]["filter"].setInput( self["tripleNestedMiddleFilter"]["out"] )
			self["tripleNestedMiddleInstancer"]["prototypes"].setInput( self["tripleNestedMiddlePrototypeParent"]["out"] )
			self["tripleNestedMiddleInstancer"]["out"].setInput( self["tripleNestedMiddleInstancer"]["BoxOut"]["__out"] )
			self["tripleNestedMiddleInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

			self["doubleNestedPoints"] = GafferScene.Plane()
			self["doubleNestedPoints"]["transform"]["translate"].setValue( imath.V3f( 0, 0, 1.1 ) )

			self["doubleNestedFilter"] = GafferScene.PathFilter()
			self["doubleNestedFilter"]["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )

			self["doubleNestedShuffle"] = GafferScene.ShufflePrimitiveVariables()
			self["doubleNestedShuffle"]["in"].setInput( self["doubleNestedPoints"]["out"] )
			self["doubleNestedShuffle"]["filter"].setInput( self["doubleNestedFilter"]["out"] )
			self["doubleNestedShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "P", "testVarA" ) )
			self["doubleNestedShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "uv", "testVarB" ) )

			self["doubleNestedResample"] = GafferScene.ResamplePrimitiveVariables()
			self["doubleNestedResample"]["in"].setInput( self["doubleNestedShuffle"]["out"] )
			self["doubleNestedResample"]["filter"].setInput( self["doubleNestedFilter"]["out"] )
			self["doubleNestedResample"]["names"].setValue( 'testVarB' )

			self["doubleNestedInnerPrototype"] = GafferScene.Cube()
			self["doubleNestedInnerPrototype"]["dimensions"].setValue( imath.V3f( 0.5, 0.25, 0.25 ) )

			self["doubleNestedInstancer"] = GafferScene.PointInstancer()
			self["doubleNestedInstancer"]["in"].setInput( self["doubleNestedResample"]["out"] )
			self["doubleNestedInstancer"]["filter"].setInput( self["doubleNestedFilter"]["out"] )
			self["doubleNestedInstancer"]["prototypes"].setInput( self["doubleNestedInnerPrototype"]["out"] )
			self["doubleNestedInstancer"]["out"].setInput( self["doubleNestedInstancer"]["BoxOut"]["__out"] )
			self["doubleNestedInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

			self["firstLevelPrototype"] = GafferScene.Sphere()
			self["firstLevelPrototype"]["divisions"].setValue( imath.V2i( 3, 6 ) )

			self["firstLevelGroup"] = GafferScene.Group()
			self["firstLevelGroup"]["in"][0].setInput( self["tripleNestedMiddleInstancer"]["out"] )
			self["firstLevelGroup"]["in"][1].setInput( self["firstLevelPrototype"]["out"] )
			self["firstLevelGroup"]["in"][2].setInput( self["doubleNestedInstancer"]["out"] )

			self["basePoints"] = GafferScene.Plane()
			self["basePoints"]["transform"]["rotate"].setValue( imath.V3f( 90, 0, 0 ) )
			self["basePoints"]["dimensions"].setValue( imath.V2f( 10.0 ) )
			self["basePoints"]["divisions"].setValue( imath.V2i( 2 ) )

			self["baseFilter"] = GafferScene.PathFilter()
			self["baseFilter"]["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )

			self["baseFreezeTransform"] = GafferScene.FreezeTransform()
			self["baseFreezeTransform"]["in"].setInput( self["basePoints"]["out"] )
			self["baseFreezeTransform"]["filter"].setInput( self["baseFilter"]["out"] )

			self["baseShuffle"] = GafferScene.ShufflePrimitiveVariables()
			self["baseShuffle"]["in"].setInput( self["baseFreezeTransform"]["out"] )
			self["baseShuffle"]["filter"].setInput( self["baseFilter"]["out"] )
			self["baseShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "P", "testVarA" ) )
			self["baseShuffle"]["shuffles"].addChild( Gaffer.ShufflePlug( "uv", "testVarB" ) )

			self["baseResample"] = GafferScene.ResamplePrimitiveVariables()
			self["baseResample"]["in"].setInput( self["baseShuffle"]["out"] )
			self["baseResample"]["filter"].setInput( self["baseFilter"]["out"] )
			self["baseResample"]["names"].setValue( 'testVarB' )

			self["baseInstancer"] = GafferScene.PointInstancer()
			self["baseInstancer"]["in"].setInput( self["baseResample"]["out"] )
			self["baseInstancer"]["filter"].setInput( self["baseFilter"]["out"] )
			self["baseInstancer"]["prototypes"].setInput( self["firstLevelGroup"]["out"] )
			self["baseInstancer"]["out"].setInput( self["baseInstancer"]["BoxOut"]["__out"] )
			self["baseInstancer"]["prototypeIndexMode"].setValue( 1 )
			self["baseInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [ '/group' ] ) )

			self["out"].setInput( self["baseInstancer"]["out"] )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenComplexNestedInstancer( self ) :

		instancer = self.ComplexNestedInstancer()

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				instancer["out"].object( "/plane" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				instancer["out"]
			)

		# check that everything is populated as expected
		self.assertEqual( sum( [i.numPoints for i in flattened.values()] ), 1125 )

		# If the top level instancer is setting all the primvars, then everything gets the same primvars,
		# and we get one chunk with all instances.
		self.assertEqual( len( flattened ), 1 )
		self.assertEqual( set( next( iter( flattened.values() ) ).instanceAttributes().keys() ), set( [ "testVarA", "testVarB", "N" ] ) )

		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		# Disable a primvar on some instances
		instancer["doubleNestedShuffle"]["shuffles"][0]["enabled"].setValue( False )
		instancer["baseShuffle"]["shuffles"][0]["enabled"].setValue( False )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				instancer["out"].object( "/plane" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				instancer["out"]
			)

		# Still get the same total number of points
		self.assertEqual( sum( [i.numPoints for i in flattened.values()] ), 1125 )

		# Now we've got two chunks
		self.assertEqual( len( flattened ), 2 )

		# The chunk names are based on a hash of the prim var names in the chunk
		chunk1Key = IECore.MurmurHash( "aa9d3f3b51ef9efae3b426f269514dc5" )
		chunk2Key = IECore.MurmurHash( "bae04d83ccc4c9b6ccfe9c8e5773cc82" )

		# Most of the points still have all prim vars set
		self.assertEqual( flattened[chunk1Key].instanceAttributes().keys(), set( [ "testVarA", "testVarB", "N" ] ) )
		self.assertEqual( flattened[chunk1Key].numPoints, 1080 )

		# These 45 points don't have testVarA set
		self.assertEqual( flattened[chunk2Key].instanceAttributes().keys(), set( [ "testVarB", "N" ] ) )
		self.assertEqual( flattened[chunk2Key].numPoints, 45 )

		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testNestedWrongInterpolation( self ) :

		instancer = self.ComplexNestedInstancer()

		i = instancer["tripleNestedInnerInstancer"]["out"].object( "/sphere" )
		self.assertEqual( set( i.instanceAttributes().keys() ), { 'N', 'testVarA', 'testVarB' })

		instancer["tripleNestedInnerResample"]["enabled"].setValue( False )

		# Facevarying primvars are simply ignored
		i = instancer["tripleNestedInnerInstancer"]["out"].object( "/sphere" )
		self.assertEqual( set( i.instanceAttributes().keys() ), { 'N', 'testVarA' })

		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testNestedWrongType( self ) :

		prototype = GafferScene.Cube()
		prototype["dimensions"].setValue( imath.V3f( 0.5, 0.25, 0.25 ) )

		points = GafferScene.Plane()

		planeFilter = GafferScene.PathFilter()
		planeFilter["paths"].setValue( IECore.StringVectorData( [ '/plane' ] ) )

		shuffle1 = GafferScene.ShufflePrimitiveVariables()
		shuffle1["shuffles"].addChild( Gaffer.ShufflePlug( "shuffle0", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic, ) )
		shuffle1["in"].setInput( points["out"] )
		shuffle1["filter"].setInput( planeFilter["out"] )
		shuffle1["shuffles"]["shuffle0"]["source"].setValue( 'P' )
		shuffle1["shuffles"]["shuffle0"]["destination"].setValue( 'testVar' )

		offsetPoints = GafferScene.Plane()
		offsetPoints["transform"]["translate"].setValue( imath.V3f( 0, 0, 1 ) )

		shuffle2 = GafferScene.ShufflePrimitiveVariables()
		shuffle2["shuffles"].addChild( Gaffer.ShufflePlug( "shuffle0", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic, ) )
		shuffle2["in"].setInput( offsetPoints["out"] )
		shuffle2["filter"].setInput( planeFilter["out"] )
		shuffle2["shuffles"]["shuffle0"]["source"].setValue( 'uv' )
		shuffle2["shuffles"]["shuffle0"]["destination"].setValue( 'testVar' )

		resample = GafferScene.ResamplePrimitiveVariables()
		resample["in"].setInput( shuffle2["out"] )
		resample["filter"].setInput( planeFilter["out"] )
		resample["names"].setValue( 'testVar' )

		nestedInstancer1 = GafferScene.PointInstancer()
		nestedInstancer1["in"].setInput( shuffle1["out"] )
		nestedInstancer1["filter"].setInput( planeFilter["out"] )
		nestedInstancer1["prototypes"].setInput( prototype["out"] )
		nestedInstancer1["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

		nestedInstancer2 = GafferScene.PointInstancer()
		nestedInstancer2["in"].setInput( resample["out"] )
		nestedInstancer2["filter"].setInput( planeFilter["out"] )
		nestedInstancer2["prototypes"].setInput( prototype["out"] )
		nestedInstancer2["prototypesList"].setValue( IECore.StringVectorData( [ '/cube' ] ) )

		group = GafferScene.Group()
		group["in"][0].setInput( nestedInstancer1["out"] )
		group["in"][1].setInput( nestedInstancer2["out"] )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "group" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( group["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )
			with IECore.CapturingMessageHandler() as mh :
				flattened = GafferScene.Private.PointInstancerAlgo.flatten(
					parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
					parent["out"]
				)

		self.assertEqual( len( mh.messages ), 1 )
		self.assertEqual( mh.messages[0].level, IECore.Msg.Level.Warning )
		self.assertEqual( mh.messages[0].message,
			'While flattening to render, data type mismatch for "testVar" between "V3fVectorData" and "V2fVectorData"'
		)

		self.assertEqual( next( iter( flattened.values() ) )["testVar"].data, IECore.V3fVectorData(
			[ imath.V3f( i[0], i[1], 0 ) for i in [
				( -0.5, -0.5 ), ( 0.5, -0.5), ( -0.5, 0.5 ), ( 0.5, 0.5 ),
				( 0, 0 ), ( 0, 0 ), ( 0, 0 ), ( 0, 0 )
			] ], IECore.GeometricData.Interpretation.Point
		) )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testNestedAbsolutePath( self ) :

		prototype = GafferScene.Cube()
		prototype["dimensions"].setValue( imath.V3f( 0.5, 0.25, 0.25 ) )

		altPrototype = GafferScene.Cube()
		altPrototype["name"].setValue( "altPrototype" )
		altPrototype["dimensions"].setValue( imath.V3f( 1, 2, 3 ) )

		nestedPointInstancer = IECoreScene.PointInstancer( 1 )
		nestedPointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		nestedPointInstancer.setPrototypes( IECore.StringVectorData( [ "cube" ] ) )
		nestedPointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		nestedPointInstancerNode = GafferScene.ObjectToScene()
		nestedPointInstancerNode["object"].setValue( nestedPointInstancer )
		nestedPointInstancerNode["name"].setValue( "nestedInstancer" )

		nestedParent = GafferScene.Parent()
		nestedParent["in"].setInput( nestedPointInstancerNode["out"] )
		nestedParent["children"][0].setInput( prototype["out"] )
		nestedParent["parent"].setValue( "/nestedInstancer" )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [ imath.V3f( 1, 2, 3 ) ] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "nestedInstancer" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( nestedParent["out"] )
		parent["children"][1].setInput( altPrototype["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual(
			list( next( iter( flattened.values() ) ).getPrototypes() ),
			[ '/instancer/nestedInstancer/cube' ]
		)
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

		# Use a prototype from the top level that isn't within the nested instancer
		nestedPointInstancer.setPrototypes( IECore.StringVectorData( [ "/instancer/altPrototype" ] ) )
		nestedPointInstancerNode["object"].setValue( nestedPointInstancer )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual(
			list( next( iter( flattened.values() ) ).getPrototypes() ),
			[ '/instancer/altPrototype' ]
		)
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

		# Using absolute paths at the top level works too
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "/instancer/nestedInstancer" ] ) )
		pointInstancerNode["object"].setValue( pointInstancer )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual(
			list( next( iter( flattened.values() ) ).getPrototypes() ),
			[ '/instancer/altPrototype' ]
		)
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testNestedVisibilityPrimVar( self ) :

		prototype = GafferScene.Cube()
		prototype["dimensions"].setValue( imath.V3f( 0.5, 0.25, 0.25 ) )

		nestedPointInstancer = IECoreScene.PointInstancer( 1 )
		nestedPointInstancer.setPosition( IECore.V3fVectorData( [
			imath.V3f( 1, 0, 0 ), imath.V3f( 2, 0, 0 ), imath.V3f( 3, 0, 0 )
		] ) )
		nestedPointInstancer.setPrototypes( IECore.StringVectorData( [ "cube" ] ) )
		nestedPointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0 ] ) )

		nestedPointInstancerNode = GafferScene.ObjectToScene()
		nestedPointInstancerNode["object"].setValue( nestedPointInstancer )
		nestedPointInstancerNode["name"].setValue( "nestedInstancer" )

		nestedParent = GafferScene.Parent()
		nestedParent["in"].setInput( nestedPointInstancerNode["out"] )
		nestedParent["children"][0].setInput( prototype["out"] )
		nestedParent["parent"].setValue( "/nestedInstancer" )

		pointInstancer = IECoreScene.PointInstancer( 1 )
		pointInstancer.setPosition( IECore.V3fVectorData( [
			imath.V3f( 0, 1, 0 ), imath.V3f( 0, 2, 0 ), imath.V3f( 0, 3, 0 )
		] ) )
		pointInstancer.setPrototypes( IECore.StringVectorData( [ "nestedInstancer" ] ) )
		pointInstancer.setPrototypeIndex( IECore.IntVectorData( [ 0, 0, 0 ] ) )

		pointInstancerNode = GafferScene.ObjectToScene()
		pointInstancerNode["object"].setValue( pointInstancer )
		pointInstancerNode["name"].setValue( "instancer" )

		parent = GafferScene.Parent()
		parent["in"].setInput( pointInstancerNode["out"] )
		parent["children"][0].setInput( nestedParent["out"] )
		parent["parent"].setValue( "/instancer" )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual( next( iter( flattened.values() ) ).numPoints, 9 )
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

		nestedPointInstancer.setInvisibleIDs( IECore.Int64VectorData( [ 1 ] ) )
		nestedPointInstancerNode["object"].setValue( nestedPointInstancer )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual( next( iter( flattened.values() ) ).numPoints, 6 )
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

		pointInstancer.setInvisibleIDs( IECore.Int64VectorData( [ 0 ] ) )
		pointInstancerNode["object"].setValue( pointInstancer )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual( next( iter( flattened.values() ) ).numPoints, 4 )
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

		nestedPointInstancer.setInvisibleIDs( IECore.Int64VectorData( [ 0, 1, 2 ] ) )
		nestedPointInstancerNode["object"].setValue( nestedPointInstancer )

		with Gaffer.Context() as context :

			context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/instancer" )

			flattened = GafferScene.Private.PointInstancerAlgo.flatten(
				parent["out"].object( "/instancer" ), GafferScene.Private.RendererAlgo.RenderOptions(),
				parent["out"]
			)

		self.assertEqual( len( flattened ), 0 )
		self.assertMatchesNaiveFlatten( parent["out"], "/instancer" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenComplexTransforms( self ) :

		instancer = self.ComplexNestedInstancer()

		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		nodesWithTransforms = [
			"tripleNestedInnerPoints", "tripleNestedInnerPrototype", "tripleNestedMiddlePoints",
			"tripleNestedMiddlePrototype", "doubleNestedPoints", "doubleNestedInnerPrototype",
			"firstLevelPrototype", "firstLevelGroup", "basePoints"
		]

		random.seed( 42 )
		for node in nodesWithTransforms:
			instancer[node]["transform"]["translate"].setValue( 4 * imath.V3f( random.random(), random.random(), random.random() ) - 2 )
			instancer[node]["transform"]["rotate"].setValue( 360 * imath.V3f( random.random(), random.random(), random.random() ) )
			instancer[node]["transform"]["scale"].setValue( imath.V3f( 0.75 + 0.5 * random.random() ) )
			self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenComplexPrimitiveVariables( self ) :

		instancer = self.ComplexNestedInstancer()

		for i in range( 64 ):
			# Brute force test all the places we could have one primvar set or not set
			instancer["tripleNestedInnerShuffle"]["shuffles"][0]["enabled"].setValue( i & 1 )
			instancer["tripleNestedMiddleShuffle"]["shuffles"][0]["enabled"].setValue( i & 2 )
			instancer["doubleNestedShuffle"]["shuffles"][0]["enabled"].setValue( i & 4 )
			instancer["baseShuffle"]["shuffles"][0]["enabled"].setValue( i & 8 )

			# Toggle off on/off the other primvar
			instancer["tripleNestedInnerShuffle"]["shuffles"][1]["enabled"].setValue( i & 16 )
			instancer["tripleNestedMiddleShuffle"]["shuffles"][1]["enabled"].setValue( i & 16 )
			instancer["doubleNestedShuffle"]["shuffles"][1]["enabled"].setValue( i & 16 )
			instancer["baseShuffle"]["shuffles"][1]["enabled"].setValue( i & 16 )

			# Also play with whether each prototype includes several things combined, or alternates
			# between them
			if i & 32:
				instancer["baseInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [
					'/group/cube',
					'/group/sphere',
					'/group/plane'
				] ) )
			else:
				instancer["baseInstancer"]["prototypesList"].setValue( IECore.StringVectorData( [ '/group' ] ) )

			with self.subTest( i = i ):
				self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenHierarchicalWithVisibility( self ) :

		instancer = self.ComplexNestedInstancer()

		# Insert attributes nodes to toggle visibility throughout the hierarchy
		instancer["doubleNestedInnerPrototypeAttributes"] = GafferScene.StandardAttributes()
		instancer["doubleNestedInnerPrototypeAttributes"]["in"].setInput( instancer["doubleNestedInnerPrototype"]["out"] )
		instancer["doubleNestedInstancer"]["prototypes"].setInput( instancer["doubleNestedInnerPrototypeAttributes"]["out"] )

		instancer["tripleNestedMiddlePointsAttributes"] = GafferScene.StandardAttributes()
		instancer["tripleNestedMiddlePointsAttributes"]["in"].setInput( instancer["tripleNestedMiddlePoints"]["out"] )
		instancer["tripleNestedMiddleShuffle"]["in"].setInput( instancer["tripleNestedMiddlePointsAttributes"]["out"] )

		instancer["tripleNestedMiddlePrototypeAttributes"] = GafferScene.StandardAttributes()
		instancer["tripleNestedMiddlePrototypeAttributes"]["in"].setInput( instancer["tripleNestedMiddlePrototype"]["out"] )
		instancer["tripleNestedMiddlePrototypeParent"]["in"].setInput( instancer["tripleNestedMiddlePrototypeAttributes"]["out"] )

		instancer["tripleNestedInnerPrototypeAttributes"] = GafferScene.StandardAttributes()
		instancer["tripleNestedInnerPrototypeAttributes"]["in"].setInput( instancer["tripleNestedInnerPrototype"]["out"] )
		instancer["tripleNestedInnerInstancer"]["prototypes"].setInput( instancer["tripleNestedInnerPrototypeAttributes"]["out"] )

		instancer["tripleNestedMiddlePointsAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( True )
		instancer["tripleNestedMiddlePrototypeAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( True )
		instancer["doubleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( True )
		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( True )

		def flattenedPointCount():
			with Gaffer.Context() as context :

				context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
				flattened = GafferScene.Private.PointInstancerAlgo.flatten(
					instancer["out"].object( "/plane" ), GafferScene.Private.RendererAlgo.RenderOptions(),
					instancer["out"]
				)
				return sum( [i.numPoints for i in flattened.values()] )

		self.assertEqual( flattenedPointCount(), 1125 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( False )

		self.assertEqual( flattenedPointCount(), 117 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["doubleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( False )

		self.assertEqual( flattenedPointCount(), 81 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedMiddlePrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( False )

		self.assertEqual( flattenedPointCount(), 9 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedMiddlePointsAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( False )

		self.assertEqual( flattenedPointCount(), 9 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["doubleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( True )

		self.assertEqual( flattenedPointCount(), 45 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( True )
		self.assertEqual( flattenedPointCount(), 45 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"]["scene:visible"]["value"].setValue( True )

		self.assertEqual( flattenedPointCount(), 45 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

		instancer["tripleNestedMiddlePointsAttributes"]["attributes"]["scene:visible"]["enabled"].setValue( True )

		self.assertEqual( flattenedPointCount(), 45 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane" )

	@GafferTest.TestRunner.CategorisedTestMethod( { "pointInstancer" } )
	def testFlattenHierarchicalWithPurpose( self ) :

		instancer = self.ComplexNestedInstancer()

		# Insert attributes nodes to toggle visibility throughout the hierarchy
		instancer["doubleNestedInnerPrototypeAttributes"] = GafferScene.CustomAttributes()
		instancer["doubleNestedInnerPrototypeAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "default", defaultEnabled = True ) )
		instancer["doubleNestedInnerPrototypeAttributes"]["in"].setInput( instancer["doubleNestedInnerPrototype"]["out"] )
		instancer["doubleNestedInstancer"]["prototypes"].setInput( instancer["doubleNestedInnerPrototypeAttributes"]["out"] )

		instancer["tripleNestedMiddlePointsAttributes"] = GafferScene.CustomAttributes()
		instancer["tripleNestedMiddlePointsAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "default", defaultEnabled = True ) )
		instancer["tripleNestedMiddlePointsAttributes"]["in"].setInput( instancer["tripleNestedMiddlePoints"]["out"] )
		instancer["tripleNestedMiddleShuffle"]["in"].setInput( instancer["tripleNestedMiddlePointsAttributes"]["out"] )

		instancer["tripleNestedMiddlePrototypeAttributes"] = GafferScene.CustomAttributes()
		instancer["tripleNestedMiddlePrototypeAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "default", defaultEnabled = True ) )
		instancer["tripleNestedMiddlePrototypeAttributes"]["in"].setInput( instancer["tripleNestedMiddlePrototype"]["out"] )
		instancer["tripleNestedMiddlePrototypeParent"]["in"].setInput( instancer["tripleNestedMiddlePrototypeAttributes"]["out"] )

		instancer["tripleNestedInnerPrototypeAttributes"] = GafferScene.CustomAttributes()
		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"].addChild( Gaffer.NameValuePlug( "usd:purpose", "default", defaultEnabled = True ) )
		instancer["tripleNestedInnerPrototypeAttributes"]["in"].setInput( instancer["tripleNestedInnerPrototype"]["out"] )
		instancer["tripleNestedInnerInstancer"]["prototypes"].setInput( instancer["tripleNestedInnerPrototypeAttributes"]["out"] )

		options = GafferScene.Private.RendererAlgo.RenderOptions()
		options.includedPurposes = IECore.StringVectorData( [ "default" ] )

		def flattenedPointCount():
			with Gaffer.Context() as context :

				context["scene:path"] = GafferScene.ScenePlug.stringToPath( "/plane" )
				flattened = GafferScene.Private.PointInstancerAlgo.flatten(
					instancer["out"].object( "/plane" ), options,
					instancer["out"]
				)
				return sum( [i.numPoints for i in flattened.values()] )

		self.assertEqual( flattenedPointCount(), 1125 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )

		instancer["tripleNestedInnerPrototypeAttributes"]["attributes"][0]["value"].setValue( "render" )

		self.assertEqual( flattenedPointCount(), 117 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )

		instancer["doubleNestedInnerPrototypeAttributes"]["attributes"][0]["value"].setValue( "render" )

		self.assertEqual( flattenedPointCount(), 81 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )

		instancer["tripleNestedMiddlePrototypeAttributes"]["attributes"][0]["value"].setValue( "render" )

		self.assertEqual( flattenedPointCount(), 9 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )

		instancer["tripleNestedMiddlePointsAttributes"]["attributes"][0]["value"].setValue( "render" )

		self.assertEqual( flattenedPointCount(), 9 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )

		instancer["tripleNestedMiddlePrototypeAttributes"]["attributes"][0]["value"].setValue( "default" )
		self.assertEqual( flattenedPointCount(), 9 )
		self.assertMatchesNaiveFlatten( instancer["out"], "/plane", options )
