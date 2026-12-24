##########################################################################
#
#  Copyright (c) 2026, Cinesite VFX Ltd. All rights reserved.
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions are
#  met:
#
#     * Redistributions of source code must retain the above copyright
#       notice, this list of conditions and the following disclaimer.
#
#     * Redistributions in binary form must reproduce the above copyright
#       notice, this list of conditions and the following disclaimer in the
#       documentation and/or other materials provided with the distribution.
#
#     * Neither the name of Image Engine Design nor the names of any
#       other contributors to this software may be used to endorse or
#       promote products derived from this software without specific prior
#       written permission.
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

import pathlib
import unittest

import arnold

import IECoreArnold
import IECoreVDB
import GafferTest

class VDBAlgoTest( GafferTest.TestCase ) :

	@unittest.skipIf( not hasattr( arnold, "AiVolumeFileMakeLODs" ), "Volume LOD not supported" )
	def testMipMapGridNames( self ) :

		vdbPath = str( pathlib.Path( __file__ ).parents[4] / "python" / "GafferVDBTest" / "data" / "smoke.vdb" )
		vdbLODPath = str( self.temporaryDirectory() / "smokeLOD.vdb" )
		self.assertTrue( arnold.AiVolumeFileMakeLODs( vdbPath, vdbLODPath, 4 ) )

		vdb = IECoreVDB.VDBObject.load( vdbLODPath )
		self.assertEqual( set( vdb.fieldNames() ), { f"density_level_{l}" for l in range( 4 ) } )

		with IECoreArnold.UniverseBlock( writable = True ) as universe :
			volumeNode = IECoreArnold.NodeAlgo.convert( vdb, universe, "test" )
			self.assertTrue( arnold.AiNodeIs( volumeNode, "volume" ) )
			grids = arnold.AiNodeGetArray( volumeNode, "grids" )
			self.assertEqual( arnold.AiArrayGetNumElements( grids.contents ), 1 )
			self.assertEqual( arnold.AiArrayGetStr( grids, 0 ), "density" )

	def testConsistentMemoryField( self ) :

		vdbPath = str( pathlib.Path( __file__ ).parents[4] / "python" / "GafferVDBTest" / "data" / "multiGrid.vdb" )
		vdb = IECoreVDB.VDBObject.loadAll( vdbPath )[1]

		with IECoreArnold.UniverseBlock( writable = True ) as universe :
			volumeNode = IECoreArnold.NodeAlgo.convert( vdb, universe, "test" )
			self.assertTrue( arnold.AiNodeIs( volumeNode, "volume" ) )
			grids = arnold.AiNodeGetArray( volumeNode, "grids" )
			self.assertEqual( arnold.AiArrayGetNumElements( grids.contents ), 4 )
			self.assertEqual( set( arnold.AiArrayGetStr( grids, i ) for i in range( 0, 4 ) ), { "density[1]", "temperature[1]", "vel[1]", "flame[1]" } )

		# Taking any of the fields makes all grids come from memory
		field = vdb.writableField( "density" )

		with IECoreArnold.UniverseBlock( writable = True ) as universe :
			volumeNode = IECoreArnold.NodeAlgo.convert( vdb, universe, "test" )
			self.assertTrue( arnold.AiNodeIs( volumeNode, "volume" ) )
			grids = arnold.AiNodeGetArray( volumeNode, "grids" )
			self.assertEqual( arnold.AiArrayGetNumElements( grids.contents ), 4 )
			self.assertEqual( set( arnold.AiArrayGetStr( grids, i ) for i in range( 0, 4 ) ), { "density", "temperature", "vel", "flame" } )
