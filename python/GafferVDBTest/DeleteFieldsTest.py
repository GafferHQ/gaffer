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
#      * Neither the name of Image Engine Design Inc nor the names of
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

import IECore

import GafferVDB
import GafferVDBTest
import GafferScene

class DeleteFieldsTest( GafferVDBTest.VDBTestCase ) :

	def test( self ) :

		smoke = GafferScene.SceneReader()
		smoke["fileName"].setValue( self.dataDir / "smoke.vdb" )
		self.assertEqual( smoke["out"].object( "/vdb" ).fieldNames(), [ "density" ] )

		points = GafferScene.SceneReader()
		points["fileName"].setValue( self.dataDir / "points.vdb" )
		self.assertEqual( points["out"].object( "/vdb" ).fieldNames(), [ "points" ] )

		group = GafferScene.Group()
		group["in"][0].setInput( smoke["out"] )
		group["in"][1].setInput( points["out"] )

		pathFilter = GafferScene.PathFilter()

		deleteFields = GafferVDB.DeleteFields()
		deleteFields["in"].setInput( group["out"] )
		deleteFields["filter"].setInput( pathFilter["out"] )

		self.assertScenesEqual( deleteFields["out"], deleteFields["in"] )
		self.assertSceneHashesEqual( deleteFields["out"], deleteFields["in"] )

		pathFilter["paths"].setValue(
			IECore.StringVectorData( [ "/group/*" ] )
		)

		self.assertScenesEqual( deleteFields["out"], deleteFields["in"] )

		deleteFields["fields"].setValue( "points" )
		self.assertEqual( deleteFields["out"].object( "/group/vdb" ).fieldNames(), [ "density" ] )
		self.assertEqual( deleteFields["out"].object( "/group/vdb1" ).fieldNames(), [] )

		deleteFields["mode"].setValue( deleteFields.Mode.Keep )
		self.assertEqual( deleteFields["out"].object( "/group/vdb" ).fieldNames(), [] )
		self.assertEqual( deleteFields["out"].object( "/group/vdb1" ).fieldNames(), [ "points" ] )
