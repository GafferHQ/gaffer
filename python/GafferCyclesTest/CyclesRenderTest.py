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

import unittest

import imath

import GafferCycles
import GafferSceneTest

class CyclesRenderTest( GafferSceneTest.RenderTest ) :

	renderer = "Cycles"
	pointInstancerSupported = True
	oslSurfaceSupported = True

	@unittest.expectedFailure # No instance ID output available in Cycles
	def testPointInstancerIDOutputs( self ) :

		GafferSceneTest.RenderTest.testPointInstancerIDOutputs( self )

	def _createConstantShader( self ) :

		shader = GafferCycles.CyclesShader()
		shader.loadShader( "emission" )
		shader["parameters"]["strength"].setValue( 1 )
		return shader, shader["parameters"]["color"], shader["out"]["emission"]

	def _createColorAttributeReader( self, attributeName ) :

		shader = GafferCycles.CyclesShader()
		shader.loadShader( "attribute" )
		shader["parameters"]["attribute"].setValue( attributeName )
		return shader, shader["out"]["color"]

	def _createDiffuseShader( self ) :

		shader = GafferCycles.CyclesShader()
		shader.loadShader( "diffuse_bsdf" )
		return shader, shader["parameters"]["color"], shader["out"]["BSDF"]

	def _createEmissiveShader( self ) :

		shader = GafferCycles.CyclesShader()
		shader.loadShader( "principled_bsdf" )
		shader["parameters"]["base_color"].setValue( imath.Color3f( 0.0 ) )
		shader["parameters"]["specular_ior_level"].setValue( 0.0 )
		shader["parameters"]["emission_strength"].setValue( 1.0 )
		return shader, shader["parameters"]["emission_color"], shader["out"]["BSDF"]

	def _createPointLight( self ) :

		light = GafferCycles.CyclesLight()
		light.loadShader( "point_light" )
		return light, light["parameters"]["color"]

	def _createDistantLight( self ) :

		light = GafferCycles.CyclesLight()
		light.loadShader( "distant_light" )
		return light, light["parameters"]["color"]

	def _cameraVisibilityAttribute( self ) :

		return "cycles:visibility:camera"

	def _createOptions( self ) :

		# Options that speed up the render, which can otherwise take
		# longer than we might want.

		options = GafferCycles.CyclesOptions()

		options["options"]["cycles:integrator:max_bounce"]["enabled"].setValue( True )
		options["options"]["cycles:integrator:max_bounce"]["value"].setValue( 0 )

		options["options"]["cycles:session:samples"]["enabled"].setValue( True )
		options["options"]["cycles:session:samples"]["value"].setValue( 16 )

		return options

	def _createCheckerShader( self ) :

		shader = GafferCycles.CyclesShader()
		shader.loadShader( "checker_texture" )
		return shader, shader["parameters"]["color1"], shader["parameters"]["color2"], shader["out"]["color"]

	@unittest.skip( "Instance IDs only work with encapsulated instancers. We don't have encapsulation support yet in our Cycles backend" )
	def testInstanceIDOutput( self ) :

		pass

	@unittest.skip( "Cycles backend doesn't support ramps" )
	def testForwardCompatibilityOSLShaders( self ) :

		pass

