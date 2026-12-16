##########################################################################
#
#  Copyright (c) 2011-2012, John Haddon. All rights reserved.
#  Copyright (c) 2012-2015, Image Engine Design Inc. All rights reserved.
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

import os
import re
import traceback
import functools

import IECore

import Gaffer
import GafferScene
import GafferUI
import GafferDispatchUI
import GafferSceneUI

# ScriptWindow menu
##########################################################################

scriptWindowMenu = GafferUI.ScriptWindow.menuDefinition( application )

GafferUI.ApplicationMenu.appendDefinitions( scriptWindowMenu, prefix="/Gaffer" )
GafferUI.FileMenu.appendDefinitions( scriptWindowMenu, prefix="/File" )
GafferUI.EditMenu.appendDefinitions( scriptWindowMenu, prefix="/Edit" )
GafferUI.LayoutMenu.appendDefinitions( scriptWindowMenu, name="/Layout" )
GafferUI.GraphBookmarksUI.appendScriptWindowMenuDefinitions( scriptWindowMenu, prefix="/Edit" )

# Turn on backups by default, so they are supported by the open functions
# in the file menu. They can be turned off again in the preferences menu.
GafferUI.Backups.acquire( application )

## Help menu
###########################################################################

def addHelpMenuItems( items ) :

	for menuItem, url in items:

		if url and "://" not in url :
			url = os.path.expandvars( url )
			url = "file://" + url if os.path.isfile( url ) else ""

		scriptWindowMenu.append(
			"/Help/" + menuItem,
			{
				"divider" : url is None,
				"command" : functools.partial( GafferUI.showURL, url ),
				"active" : bool( url )
			}
		)

addHelpMenuItems( [
		( "User Guide", "$GAFFER_ROOT/doc/gaffer/html/index.html" ),
		( "Node Reference", "$GAFFER_ROOT/doc/gaffer/html/Reference/NodeReference/index.html" ),
		( "Keyboard Shortcuts", "$GAFFER_ROOT/doc/gaffer/html/Interface/ControlsAndShortcuts/index.html" )
] )

GafferUI.Examples.appendExamplesSubmenuDefinition( scriptWindowMenu, "/Help/Examples" )

addHelpMenuItems( [
		( "License", "$GAFFER_ROOT/doc/gaffer/html/Appendices/License/index.html" ),
		( "LocalDocsDivider", None ),
		( "Forum", "https://groups.google.com/forum/#!forum/gaffer-dev" ),
		( "Issue Tracker", "https://github.com/GafferHQ/gaffer/issues" ),
		( "CoreDocsDivider", None )
] )


## Node creation menu
###########################################################################

moduleSearchPath = IECore.SearchPath( os.environ["PYTHONPATH"] )

nodeMenu = GafferUI.NodeMenu.acquire( application )

# For shaders of any type, never show shaders with double underscores

GafferSceneUI.ShaderUI.hideShaders( IECore.PathMatcher( [ ".../__*" ] ) )

# Hide deprecated shaders
GafferSceneUI.ShaderUI.hideShaders( IECore.PathMatcher( [ "Pattern/ColorSpline.oso", "Pattern/FloatSpline.oso" ] ) )

# Arnold nodes

if moduleSearchPath.find( "arnold" ) :

	try :

		import GafferArnold
		import GafferArnoldUI

		GafferArnoldUI.ShaderMenu.appendShaders( nodeMenu.definition() )

		nodeMenu.append( "/Arnold/Globals/Options", GafferArnold.ArnoldOptions, searchText = "ArnoldOptions" )
		nodeMenu.append( "/Arnold/Globals/Atmosphere", GafferArnold.ArnoldAtmosphere, searchText = "ArnoldAtmosphere" )
		nodeMenu.append( "/Arnold/Globals/Background", GafferArnold.ArnoldBackground, searchText = "ArnoldBackground" )
		nodeMenu.append( "/Arnold/Globals/AOVShader", GafferArnold.ArnoldAOVShader, searchText = "ArnoldAOVShader" )
		nodeMenu.append( "/Arnold/Globals/Imager", GafferArnold.ArnoldImager, searchText = "ArnoldImager" )
		nodeMenu.append( "/Arnold/Displacement", GafferArnold.ArnoldDisplacement, searchText = "ArnoldDisplacement"  )
		nodeMenu.append( "/Arnold/CameraShaders", GafferArnold.ArnoldCameraShaders, searchText = "ArnoldCameraShaders"  )
		nodeMenu.append( "/Arnold/VDB", GafferArnold.ArnoldVDB, searchText = "ArnoldVDB"  )
		nodeMenu.append( "/Arnold/Procedural", GafferArnold.ArnoldProcedural, searchText = "ArnoldProcedural"  )
		nodeMenu.append( "/Arnold/Attributes", GafferArnold.ArnoldAttributes, searchText = "ArnoldAttributes" )
		nodeMenu.append( "/Arnold/Shader Ball", GafferArnold.ArnoldShaderBall, searchText = "ArnoldShaderBall" )
		nodeMenu.append( "/Arnold/Arnold Texture Bake", GafferArnold.ArnoldTextureBake, searchText = "ArnoldTextureBake" )

		GafferArnoldUI.CacheMenu.appendDefinitions( scriptWindowMenu, "/Tools/Arnold" )

	except Exception as m :

		stacktrace = traceback.format_exc()
		IECore.msg( IECore.Msg.Level.Error, "startup/gui/menus.py", "Error loading Arnold module - \"%s\".\n %s" % ( m, stacktrace ) )

# 3delight nodes

if moduleSearchPath.find( "nsi.py" ) and moduleSearchPath.find( "GafferDelight" ) :

	try :

		import GafferOSL
		import GafferDelight
		import GafferDelightUI

		GafferDelightUI.ShaderMenu.appendShaders( nodeMenu.definition() )

		def __lightCreator( nodeName, shaderName, shape ) :

			node = GafferOSL.OSLLight( nodeName )
			node.loadShader( shaderName )

			if isinstance( shape, node.Shape ) :
				node["shape"].setValue( shape )
			else  :
				node["shape"].setValue( node.Shape.Geometry )
				node["geometryType"].setValue( "dl:environment" )
				Gaffer.Metadata.registerValue( node["geometryType"], "plugValueWidget:type", "" )
				Gaffer.Metadata.registerValue( node["geometryBound"], "plugValueWidget:type", "" )

				if shape == "distant" :
					anglePlug = Gaffer.NameValuePlug( "angle", 0.0, name = "angle", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
					node["geometryParameters"].addChild( anglePlug )
					Gaffer.Metadata.registerValue( anglePlug, "nameValuePlugPlugValueWidget:ignoreNamePlug", True )
				else :
					Gaffer.Metadata.registerValue( node["geometryParameters"], "plugValueWidget:type", "" )

			Gaffer.Metadata.registerValue( node["shape"], "plugValueWidget:type", "" )

			visibilityPlug = Gaffer.NameValuePlug( "dl:visibility.camera", False, "cameraVisibility", flags = Gaffer.Plug.Flags.Default | Gaffer.Plug.Flags.Dynamic )
			node["attributes"].addChild( visibilityPlug )
			Gaffer.Metadata.registerValue( visibilityPlug, "nameValuePlugPlugValueWidget:ignoreNamePlug", True )
			Gaffer.MetadataAlgo.setReadOnly( visibilityPlug["name"], True )

			return node

		for label, shader, shape in [
			[ "PointLight", "pointLight", GafferOSL.OSLLight.Shape.Sphere ],
			[ "SpotLight", "spotLight", GafferOSL.OSLLight.Shape.Disk ],
			[ "DistantLight", "distantLight", "distant" ],
			[ "EnvironmentLight", "environmentLight", "environment" ],
			[ "SkyLight", "hlight_sky", "environment" ],
		] :
			nodeMenu.append(
				"/3Delight/Light/" + label,
				functools.partial( __lightCreator, label, shader, shape ),
				searchText = "dl" + label
			)

		nodeMenu.append( "/3Delight/Attributes", GafferDelight.DelightAttributes, searchText = "DelightAttributes"  )
		nodeMenu.append( "/3Delight/Options", GafferDelight.DelightOptions, searchText = "DelightOptions"  )

	except Exception as m :

		stacktrace = traceback.format_exc()
		IECore.msg( IECore.Msg.Level.Error, "startup/gui/menus.py", "Error loading Delight module - \"%s\".\n %s" % ( m, stacktrace ) )

# Cycles nodes

if os.environ.get( "CYCLES_ROOT" ) and moduleSearchPath.find( "GafferCycles" ) :

	try :

		import GafferCycles
		import GafferCyclesUI

		if os.environ.get( "GAFFERCYCLES_HIDE_UI", "" ) != "1" :

			GafferCyclesUI.ShaderMenu.appendShaders( nodeMenu.definition() )

			nodeMenu.append( "/Cycles/Globals/Options", GafferCycles.CyclesOptions, searchText = "CyclesOptions" )
			nodeMenu.append( "/Cycles/Globals/Background", GafferCycles.CyclesBackground, searchText = "CyclesBackground" )
			nodeMenu.append( "/Cycles/Attributes", GafferCycles.CyclesAttributes, searchText = "CyclesAttributes" )
			nodeMenu.append( "/Cycles/Shader Ball", GafferCycles.CyclesShaderBall, searchText = "CyclesShaderBall" )

	except Exception as m :

		stacktrace = traceback.format_exc()
		IECore.msg( IECore.Msg.Level.Error, "startup/gui/menus.py", "Error loading Cycles module - \"%s\".\n %s" % ( m, stacktrace ) )

# RenderMan nodes

if (
	"RMANTREE" in os.environ and
	moduleSearchPath.find( "GafferRenderMan" ) and
	os.environ.get( "GAFFERRENDERMAN_HIDE_UI", "" ) != "1"
) :
	try :

		import GafferRenderMan
		import GafferRenderManUI

		GafferRenderManUI.RenderManShaderUI.appendShaders( nodeMenu.definition() )

		nodeMenu.append( "/RenderMan/Attributes", GafferRenderMan.RenderManAttributes, searchText = "RenderManAttributes" )
		nodeMenu.append( "/RenderMan/Integrator", GafferRenderMan.RenderManIntegrator, searchText = "RenderManIntegrator" )
		nodeMenu.append( "/RenderMan/Options", GafferRenderMan.RenderManOptions, searchText = "RenderManOptions" )
		nodeMenu.append( "/RenderMan/Display Filter", GafferRenderMan.RenderManDisplayFilter, searchText = "RenderManDisplayFilter" )
		nodeMenu.append( "/RenderMan/Sample Filter", GafferRenderMan.RenderManSampleFilter, searchText = "RenderManSampleFilter" )

	except Exception as m :

		stacktrace = traceback.format_exc()
		IECore.msg( IECore.Msg.Level.Error, "startup/gui/menus.py", "Error loading RenderMan module - \"%s\".\n %s" % ( m, stacktrace ) )

# Scene nodes

nodeMenu.append( "/Scene/File/Reader", GafferScene.SceneReader, searchText = "SceneReader" )
nodeMenu.append( "/Scene/File/Writer", GafferScene.SceneWriter, searchText = "SceneWriter" )
nodeMenu.append( "/Scene/Source/Object To Scene", GafferScene.ObjectToScene, searchText = "ObjectToScene" )
nodeMenu.append( "/Scene/Source/Image To Points", GafferScene.ImageToPoints, searchText = "ImageToPoints" )
nodeMenu.append( "/Scene/Source/Image Scatter", GafferScene.ImageScatter, searchText = "ImageScatter" )
nodeMenu.append( "/Scene/Source/Camera", GafferScene.Camera )
nodeMenu.append( "/Scene/Source/Coordinate System", GafferScene.CoordinateSystem, searchText = "CoordinateSystem" )
nodeMenu.append( "/Scene/Source/Clipping Plane", GafferScene.ClippingPlane, searchText = "ClippingPlane" )
nodeMenu.append( "/Scene/Source/External Procedural", GafferScene.ExternalProcedural, searchText = "ExternalProcedural" )
nodeMenu.append( "/Scene/Source/Grid", GafferScene.Grid )
nodeMenu.append( "/Scene/Source/Primitive/Cube", GafferScene.Cube )
nodeMenu.append( "/Scene/Source/Primitive/Plane", GafferScene.Plane )
nodeMenu.append( "/Scene/Source/Primitive/Sphere", GafferScene.Sphere )
nodeMenu.append( "/Scene/Source/Primitive/Text", GafferScene.Text )
nodeMenu.append( "/Scene/Source/Scatter", GafferScene.Scatter )
nodeMenu.append( "/Scene/Source/Point Instancer", GafferScene.PointInstancer, searchText = "PointInstancer" )
nodeMenu.append( "/Scene/Source/Instancer", GafferScene.Instancer )
nodeMenu.append( "/Scene/Source/MotionPath", GafferScene.MotionPath )
nodeMenu.append( "/Scene/Object/Primitive Variables", GafferScene.PrimitiveVariables, searchText = "PrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Copy Primitive Variables", GafferScene.CopyPrimitiveVariables, searchText = "CopyPrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Delete Primitive Variables", GafferScene.DeletePrimitiveVariables, searchText = "DeletePrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Shuffle Primitive Variables", GafferScene.ShufflePrimitiveVariables, searchText = "ShufflePrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Resample Primitive Variables", GafferScene.ResamplePrimitiveVariables, searchText = "ResamplePrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Quantize Primitive Variables", GafferScene.QuantizePrimitiveVariables, searchText = "QuantizePrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Collect Primitive Variables", GafferScene.CollectPrimitiveVariables, searchText = "CollectPrimitiveVariables" )
nodeMenu.append( "/Scene/Object/Primitive Variable Tweaks", GafferScene.PrimitiveVariableTweaks, searchText = "PrimitiveVariableTweaks" )
nodeMenu.append( "/Scene/Object/Random Primitive Variable", GafferScene.RandomPrimitiveVariable, searchText = "RandomPrimitiveVariable" )
nodeMenu.append( "/Scene/Object/Primitive Variable Type", GafferScene.PrimitiveVariableType, searchText = "PrimitiveVariableType" )
nodeMenu.append( "/Scene/Object/Primitive Variable Paint", GafferScene.PrimitiveVariablePaint, searchText = "PrimitiveVariablePaint" )
nodeMenu.append( "/Scene/Object/Orientation", GafferScene.Orientation )
nodeMenu.append( "/Scene/Object/Mesh Type", GafferScene.MeshType, searchText = "MeshType" )
nodeMenu.append( "/Scene/Object/Points Type", GafferScene.PointsType, searchText = "PointsType" )
nodeMenu.append( "/Scene/Object/Mesh To Points", GafferScene.MeshToPoints, searchText = "MeshToPoints" )
nodeMenu.append( "/Scene/Object/Wireframe", GafferScene.Wireframe )
nodeMenu.append( "/Scene/Object/Light To Camera", GafferScene.LightToCamera, searchText = "LightToCamera" )
nodeMenu.append( "/Scene/Object/Map Projection", GafferScene.MapProjection, searchText = "MapProjection" )
nodeMenu.append( "/Scene/Object/Map Offset", GafferScene.MapOffset, searchText = "MapOffset"  )
nodeMenu.append( "/Scene/Object/Parameters", GafferScene.Parameters )
nodeMenu.append( "/Scene/Object/Mesh Normals", GafferScene.MeshNormals, searchText = "MeshNormals" )
nodeMenu.append( "/Scene/Object/Mesh Tangents", GafferScene.MeshTangents, searchText = "MeshTangents", postCreator = GafferSceneUI.MeshTangentsUI.postCreate )
nodeMenu.append( "/Scene/Object/Delete Faces", GafferScene.DeleteFaces, searchText = "DeleteFaces" )
nodeMenu.append( "/Scene/Object/Delete Curves", GafferScene.DeleteCurves, searchText = "DeleteCurves" )
nodeMenu.append( "/Scene/Object/Delete Points", GafferScene.DeletePoints, searchText = "DeletePoints" )
nodeMenu.append( "/Scene/Object/Delete Object", GafferScene.DeleteObject, searchText = "DeleteObject" )
nodeMenu.append( "/Scene/Object/Copy Object", GafferScene.CopyObject, searchText = "CopyObject" )
nodeMenu.append( "/Scene/Object/Reverse Winding", GafferScene.ReverseWinding, searchText = "ReverseWinding" )
nodeMenu.append( "/Scene/Object/Mesh Distortion", GafferScene.MeshDistortion, searchText = "MeshDistortion" )
nodeMenu.append( "/Scene/Object/Mesh Segments", GafferScene.MeshSegments, searchText = "MeshSegments" )
nodeMenu.append( "/Scene/Object/Mesh Split", GafferScene.MeshSplit, searchText = "MeshSplit" )
nodeMenu.append( "/Scene/Object/Merge Meshes", GafferScene.MergeMeshes, searchText = "MergeMeshes" )
nodeMenu.append( "/Scene/Object/Merge Points", GafferScene.MergePoints, searchText = "MergePoints" )
nodeMenu.append( "/Scene/Object/Merge Curves", GafferScene.MergeCurves, searchText = "MergeCurves" )
nodeMenu.append( "/Scene/Object/Mesh Tessellate", GafferScene.MeshTessellate, searchText = "MeshTessellate" )
nodeMenu.append( "/Scene/Object/Camera Tweaks", GafferScene.CameraTweaks, searchText = "CameraTweaks" )
nodeMenu.append( "/Scene/Object/Curves Interpolation", GafferScene.CurvesInterpolation, searchText = "CurvesInterpolation" )
nodeMenu.append( "/Scene/Object/Curves Tangents", GafferScene.CurvesTangents, searchText = "CurvesTangents" )
nodeMenu.append( "/Scene/Object/Curve Sampler", GafferScene.CurveSampler, searchText = "CurveSampler" )
nodeMenu.append( "/Scene/Object/Closest Point Sampler", GafferScene.ClosestPointSampler, searchText = "ClosestPointSampler" )
nodeMenu.append( "/Scene/Object/UV Sampler", GafferScene.UVSampler, searchText = "UVSampler" )
nodeMenu.append( "/Scene/Attributes/Shader Assignment", GafferScene.ShaderAssignment, searchText = "ShaderAssignment" )
nodeMenu.append( "/Scene/Attributes/Shader Tweaks", GafferScene.ShaderTweaks, searchText = "ShaderTweaks" )
nodeMenu.append( "/Scene/Attributes/Standard Attributes", GafferScene.StandardAttributes, searchText = "StandardAttributes" )
nodeMenu.append( "/Scene/Attributes/Custom Attributes", GafferScene.CustomAttributes, searchText = "CustomAttributes" )
nodeMenu.append( "/Scene/Attributes/Delete Attributes", GafferScene.DeleteAttributes, searchText = "DeleteAttributes" )
nodeMenu.append( "/Scene/Attributes/Shuffle Attributes", GafferScene.ShuffleAttributes, searchText = "ShuffleAttributes" )
nodeMenu.append( "/Scene/Attributes/Localise Attributes", GafferScene.LocaliseAttributes, searchText = "LocaliseAttributes" )
nodeMenu.append( "/Scene/Attributes/Attribute Visualiser", GafferScene.AttributeVisualiser, searchText = "AttributeVisualiser" )
nodeMenu.append( "/Scene/Attributes/Attribute Tweaks", GafferScene.AttributeTweaks, searchText = "AttributeTweaks" )
nodeMenu.append( "/Scene/Attributes/Copy Attributes", GafferScene.CopyAttributes, searchText = "CopyAttributes" )
nodeMenu.append( "/Scene/Attributes/Collect Transforms", GafferScene.CollectTransforms, searchText = "CollectTransforms" )
nodeMenu.append( "/Scene/Filters/Set Filter", GafferScene.SetFilter, searchText = "SetFilter" )
nodeMenu.append( "/Scene/Filters/Path Filter", GafferScene.PathFilter, searchText = "PathFilter" )
nodeMenu.append( "/Scene/Filters/Union Filter", GafferScene.UnionFilter, searchText = "UnionFilter" )
nodeMenu.append( "/Scene/Hierarchy/Group", GafferScene.Group )
nodeMenu.append( "/Scene/Hierarchy/Parent", GafferScene.Parent )
nodeMenu.append( "/Scene/Hierarchy/Merge", GafferScene.MergeScenes, searchText = "MergeScenes" )
nodeMenu.append( "/Scene/Hierarchy/Duplicate", GafferScene.Duplicate )
nodeMenu.append( "/Scene/Hierarchy/SubTree", GafferScene.SubTree ) #\todo - rename to 'Subtree' (node needs to change too)
nodeMenu.append( "/Scene/Hierarchy/Prune", GafferScene.Prune )
nodeMenu.append( "/Scene/Hierarchy/Isolate", GafferScene.Isolate )
nodeMenu.append( "/Scene/Hierarchy/Collect", GafferScene.CollectScenes, searchText = "CollectScenes" )
nodeMenu.append( "/Scene/Hierarchy/Encapsulate", GafferScene.Encapsulate )
nodeMenu.append( "/Scene/Hierarchy/Unencapsulate", GafferScene.Unencapsulate )
nodeMenu.append( "/Scene/Hierarchy/Rename", GafferScene.Rename )
nodeMenu.append( "/Scene/Transform/Transform", GafferScene.Transform )
nodeMenu.append( "/Scene/Transform/Freeze Transform", GafferScene.FreezeTransform, searchText = "FreezeTransform" )
nodeMenu.append( "/Scene/Transform/Point Constraint", GafferScene.PointConstraint, searchText = "PointConstraint" )
nodeMenu.append( "/Scene/Transform/Aim Constraint", GafferScene.AimConstraint, searchText = "AimConstraint" )
nodeMenu.append( "/Scene/Transform/Parent Constraint", GafferScene.ParentConstraint, searchText = "ParentConstraint" )
nodeMenu.append( "/Scene/Transform/Framing Constraint", GafferScene.FramingConstraint, searchText = "FramingConstraint" )
nodeMenu.append( "/Scene/Transform/Reflection Constraint", GafferScene.ReflectionConstraint, searchText = "ReflectionConstraint" )
nodeMenu.append( "/Scene/Globals/Outputs", GafferScene.Outputs )
nodeMenu.append( "/Scene/Globals/Delete Outputs", GafferScene.DeleteOutputs, searchText = "DeleteOutputs" )
nodeMenu.append( "/Scene/Globals/Delete Sets", GafferScene.DeleteSets, searchText = "DeleteSets" )
nodeMenu.append( "/Scene/Globals/Standard Options", GafferScene.StandardOptions, searchText = "StandardOptions" )
nodeMenu.append( "/Scene/Globals/Custom Options", GafferScene.CustomOptions, searchText = "CustomOptions" )
nodeMenu.append( "/Scene/Globals/Delete Options", GafferScene.DeleteOptions, searchText = "DeleteOptions" )
nodeMenu.append( "/Scene/Globals/Copy Options", GafferScene.CopyOptions, searchText = "CopyOptions" )
nodeMenu.append( "/Scene/Globals/Shuffle Options", GafferScene.ShuffleOptions, searchText = "ShuffleOptions" )
nodeMenu.append( "/Scene/Globals/Option Tweaks", GafferScene.OptionTweaks, searchText = "OptionTweaks" )
nodeMenu.append( "/Scene/Globals/Set", GafferScene.Set )
nodeMenu.append( "/Scene/Globals/Set Visualiser", GafferScene.SetVisualiser, searchText = "SetVisualiser" )
nodeMenu.append( "/Scene/OpenGL/Attributes", GafferScene.OpenGLAttributes, searchText = "OpenGLAttributes" )
nodeMenu.definition().append( "/Scene/OpenGL/Shader", { "subMenu" : GafferSceneUI.OpenGLShaderUI.shaderSubMenu } )
nodeMenu.append( "/Scene/Utility/Filter Query", GafferScene.FilterQuery, searchText = "FilterQuery" )
nodeMenu.append( "/Scene/Utility/Transform Query", GafferScene.TransformQuery, searchText = "TransformQuery" )
nodeMenu.append( "/Scene/Utility/Bound Query", GafferScene.BoundQuery, searchText = "BoundQuery" )
nodeMenu.append( "/Scene/Utility/Existence Query", GafferScene.ExistenceQuery, searchText = "ExistenceQuery" )
nodeMenu.append( "/Scene/Utility/Visibility Query", GafferScene.VisibilityQuery, searchText = "VisibilityQuery" )
nodeMenu.append( "/Scene/Utility/Attribute Query", GafferScene.AttributeQuery, searchText = "AttributeQuery" )
nodeMenu.append( "/Scene/Utility/Set Query", GafferScene.SetQuery, searchText = "SetQuery" )
nodeMenu.append( "/Scene/Utility/Shader Query", GafferScene.ShaderQuery, searchText = "ShaderQuery" )
nodeMenu.append( "/Scene/Utility/Option Query", GafferScene.OptionQuery, searchText = "OptionQuery" )
nodeMenu.append( "/Scene/Utility/Primitive Query", GafferScene.PrimitiveQuery, searchText = "PrimitiveQuery" )
nodeMenu.append( "/Scene/Utility/Primitive Variable Query", GafferScene.PrimitiveVariableQuery, searchText = "PrimitiveVariableQuery" )
nodeMenu.append( "/Scene/Utility/Point Instancer Query", GafferScene.PointInstancerQuery, searchText = "PointInstancerQuery" )
nodeMenu.append( "/Scene/Utility/Camera Query", GafferScene.CameraQuery, searchText = "CameraQuery" )
nodeMenu.append( "/Scene/Utility/Scene Stats", GafferScene.SceneStats, searchText = "SceneStats" )
nodeMenu.append( "/Scene/Passes/Render Passes", GafferScene.RenderPasses, searchText = "RenderPasses" )
nodeMenu.append( "/Scene/Passes/Delete Render Passes", GafferScene.DeleteRenderPasses, searchText = "DeleteRenderPasses" )
nodeMenu.append( "/Scene/Passes/Render Pass Wedge", GafferScene.RenderPassWedge, searchText = "RenderPassWedge" )
nodeMenu.append( "/Scene/Passes/Render Pass Shader", GafferScene.RenderPassShader, searchText = "RenderPassShader" )
nodeMenu.append( "/Scene/Passes/Shuffle Render Passes", GafferScene.ShuffleRenderPasses, searchText = "ShuffleRenderPasses" )
nodeMenu.append( "/Scene/Render/Render", GafferScene.Render )
nodeMenu.append( "/Scene/Render/Interactive Render", GafferScene.InteractiveRender, searchText = "InteractiveRender" )

# Image nodes

import GafferImage
import GafferImageUI

def __contactSheetCreateCommand( menu ) :

	result = GafferImage.ContactSheet()
	result["spacing"].gang()
	result["marginTop"].setInput( result["spacing"]["y"] )
	result["marginBottom"].setInput( result["spacing"]["y"] )
	result["marginLeft"].setInput( result["spacing"]["x"] )
	result["marginRight"].setInput( result["spacing"]["x"] )

	return result

nodeMenu.append( "/Image/File/Reader", GafferImage.ImageReader, searchText = "ImageReader" )
nodeMenu.append( "/Image/File/Writer", GafferImage.ImageWriter, searchText = "ImageWriter" )
nodeMenu.append( "/Image/Shape/Rectangle", GafferImage.Rectangle, postCreator = GafferImageUI.RectangleUI.postCreate )
nodeMenu.append( "/Image/Shape/Text", GafferImage.Text, postCreator = GafferImageUI.TextUI.postCreate )
nodeMenu.append( "/Image/Pattern/Constant", GafferImage.Constant )
nodeMenu.append( "/Image/Pattern/Checkerboard", GafferImageUI.CheckerboardUI.nodeMenuCreateCommand )
nodeMenu.append( "/Image/Pattern/Ramp", GafferImage.Ramp, postCreator = GafferImageUI.RampUI.postCreate)
nodeMenu.append( "/Image/Color/Clamp", GafferImage.Clamp )
nodeMenu.append( "/Image/Color/Grade", GafferImage.Grade )
nodeMenu.append( "/Image/Color/CDL", GafferImage.CDL )
nodeMenu.append( "/Image/Color/ColorSpace", GafferImage.ColorSpace )
nodeMenu.append( "/Image/Color/DisplayTransform", GafferImage.DisplayTransform )
nodeMenu.append( "/Image/Color/LookTransform", GafferImage.LookTransform )
nodeMenu.append( "/Image/Color/LUT", GafferImage.LUT )
nodeMenu.append( "/Image/Color/Premultiply", GafferImage.Premultiply )
nodeMenu.append( "/Image/Color/Unpremultiply", GafferImage.Unpremultiply )
nodeMenu.append( "/Image/Color/Saturation", GafferImage.Saturation )
nodeMenu.append( "/Image/Filter/Blur", GafferImageUI.BlurUI.nodeMenuCreateCommand )
nodeMenu.append( "/Image/Filter/Median", GafferImageUI.MedianUI.nodeMenuCreateCommand )
nodeMenu.append( "/Image/Filter/Erode", GafferImageUI.ErodeUI.nodeMenuCreateCommand )
nodeMenu.append( "/Image/Filter/Dilate", GafferImageUI.DilateUI.nodeMenuCreateCommand )
nodeMenu.append( "/Image/Filter/BleedFill", GafferImage.BleedFill )
nodeMenu.append( "/Image/Filter/DiskBlur", GafferImage.DiskBlur )
nodeMenu.append( "/Image/Matte/Cryptomatte", GafferScene.Cryptomatte, searchText = "Cryptomatte" )
nodeMenu.append( "/Image/Merge/Contact Sheet", __contactSheetCreateCommand, searchText = "ContactSheet" )
nodeMenu.append( "/Image/Merge/Merge", GafferImage.Merge )
nodeMenu.append( "/Image/Merge/Mix", GafferImage.Mix )
nodeMenu.append( "/Image/Transform/Resize", GafferImage.Resize )
nodeMenu.append( "/Image/Transform/Transform", GafferImage.ImageTransform, searchText = "ImageTransform" )
nodeMenu.append( "/Image/Transform/Crop", GafferImage.Crop, postCreator = GafferImageUI.CropUI.postCreate )
nodeMenu.append( "/Image/Transform/Offset", GafferImage.Offset )
nodeMenu.append( "/Image/Transform/Mirror", GafferImage.Mirror )
nodeMenu.append( "/Image/Warp/VectorWarp", GafferImage.VectorWarp )
nodeMenu.append( "/Image/Channels/Shuffle", GafferImage.Shuffle, searchText = "Shuffle" )
nodeMenu.append( "/Image/Channels/Copy", GafferImage.CopyChannels, searchText = "CopyChannels" )
nodeMenu.append( "/Image/Channels/Delete", GafferImage.DeleteChannels, searchText = "DeleteChannels" )
nodeMenu.append( "/Image/Channels/Collect", GafferImage.CollectImages, searchText = "CollectImages" )
nodeMenu.append( "/Image/Utility/Metadata", GafferImage.ImageMetadata, searchText = "ImageMetadata" )
nodeMenu.append( "/Image/Utility/Delete Metadata", GafferImage.DeleteImageMetadata, searchText = "DeleteImageMetadata" )
nodeMenu.append( "/Image/Utility/Copy Metadata", GafferImage.CopyImageMetadata, searchText = "CopyImageMetadata" )
nodeMenu.append( "/Image/Utility/Shuffle Metadata", GafferImage.ShuffleImageMetadata, searchText = "ShuffleImageMetadata" )
nodeMenu.append( "/Image/Utility/Metadata Overlay", GafferImage.MetadataOverlay, searchText = "MetadataOverlay" )
nodeMenu.append( "/Image/Utility/Stats", GafferImage.ImageStats, searchText = "ImageStats" )
nodeMenu.append( "/Image/Utility/Sampler", GafferImage.ImageSampler, searchText = "ImageSampler" )
nodeMenu.append( "/Scene/Catalogue/Catalogue", GafferScene.Catalogue )
nodeMenu.append( "/Scene/Catalogue/Catalogue Select", GafferScene.CatalogueSelect )
nodeMenu.append( "/Image/Utility/FormatQuery", GafferImage.FormatQuery )
nodeMenu.append( "/Image/Utility/DataWindowQuery", GafferImage.DataWindowQuery )
nodeMenu.append( "/Image/Utility/OpenColorIO Context", GafferImage.OpenColorIOContext, searchText = "OpenColorIOContext" )
nodeMenu.append( "/Image/Deep/FlatToDeep", GafferImage.FlatToDeep, searchText = "FlatToDeep" )
nodeMenu.append( "/Image/Deep/Merge", GafferImage.DeepMerge, searchText = "DeepMerge" )
nodeMenu.append( "/Image/Deep/Tidy", GafferImage.DeepTidy, searchText = "DeepTidy" )
nodeMenu.append( "/Image/Deep/DeepToFlat", GafferImage.DeepToFlat )
nodeMenu.append( "/Image/Deep/Sample Counts", GafferImage.DeepSampleCounts, searchText = "DeepSampleCounts" )
nodeMenu.append( "/Image/Deep/Deep Sampler", GafferImage.DeepSampler, searchText = "DeepSampler" )
nodeMenu.append( "/Image/Deep/Deep Holdout", GafferImage.DeepHoldout, searchText = "DeepHoldout" )
nodeMenu.append( "/Image/Deep/Deep Recolor", GafferImage.DeepRecolor, searchText = "DeepRecolor" )
nodeMenu.append( "/Image/Deep/Deep Slice", GafferImage.DeepSlice, searchText = "DeepSlice" )
nodeMenu.append( "/Image/MultiView/Create Views", GafferImage.CreateViews, searchText = "CreateViews", postCreator = GafferImageUI.CreateViewsUI.postCreate )
nodeMenu.append( "/Image/MultiView/Select View", GafferImage.SelectView, searchText = "SelectView" )
nodeMenu.append( "/Image/MultiView/Delete Views", GafferImage.DeleteViews, searchText = "DeleteViews" )
nodeMenu.append( "/Image/MultiView/Copy Views", GafferImage.CopyViews, searchText = "CopyViews" )
nodeMenu.append( "/Image/MultiView/Anaglyph", GafferImage.Anaglyph, searchText = "Anaglyph" )

# OSL nodes

if moduleSearchPath.find( "GafferOSL" ) :

	import GafferOSL
	import GafferOSLUI

	def __shaderNodeCreator( nodeName, shaderName ) :

		node = GafferOSL.OSLShader( nodeName )
		node.loadShader( shaderName )

		return node

	GafferSceneUI.ShaderUI.appendShaders(
		nodeMenu.definition(), "/OSL/Shader",
		os.environ["OSL_SHADER_PATHS"].split( os.path.pathsep ),
		[ "oso" ],
		__shaderNodeCreator,
		searchTextPrefix = "osl",
	)

	nodeMenu.append( "/OSL/Code", GafferOSL.OSLCode, searchText = "OSLCode" )
	nodeMenu.append( "/OSL/Image", GafferOSL.OSLImage, searchText = "OSLImage" )
	nodeMenu.append( "/OSL/Object", GafferOSL.OSLObject, searchText = "OSLObject" )

	scriptWindowMenu.append(
		"/Help/Open Shading Language/Language Reference",
		{
			"command" : functools.partial( GafferUI.showURL, "https://open-shading-language.readthedocs.io" ),
		}
	)

	nodeMenu.append( "/Image/Filter/FocalBlur", GafferOSL.FocalBlur, searchText = "FocalBlur" )

# VDB nodes

import GafferVDB
import GafferVDBUI

nodeMenu.append( "/VDB/Level Set To Mesh", GafferVDB.LevelSetToMesh, searchText = "LevelSetToMesh" )
nodeMenu.append( "/VDB/Mesh To Level Set", GafferVDB.MeshToLevelSet, searchText = "MeshToLevelSet" )
nodeMenu.append( "/VDB/Points To Level Set", GafferVDB.PointsToLevelSet, searchText = "PointsToLevelSet" )
nodeMenu.append( "/VDB/Level Set Offset", GafferVDB.LevelSetOffset, searchText = "LevelSetOffset" )
nodeMenu.append( "/VDB/Level Set Smooth", GafferVDB.LevelSetSmooth, searchText = "LevelSetSmooth" )
nodeMenu.append( "/VDB/Points Grid To Points", GafferVDB.PointsGridToPoints, searchText = "PointsGridToPoints" )
nodeMenu.append( "/VDB/Sphere Level Set", GafferVDB.SphereLevelSet, searchText="SphereLevelSet")
nodeMenu.append( "/VDB/Volume Scatter", GafferVDB.VolumeScatter, searchText = "VolumeScatter" )
nodeMenu.append( "/VDB/Delete Grids", GafferVDB.DeleteGrids, searchText = "DeleteGrids" )

# USD nodes

import GafferUSD
import GafferUSDUI

def __usdShaderCreator( shaderName ) :

	node = GafferUSD.USDShader( name = shaderName )
	node.loadShader( shaderName )
	return node

for menuPath, shader in [
	[ "Preview Surface", "UsdPreviewSurface" ],
	[ "UV Texture", "UsdUVTexture" ],
	[ "Transform 2D", "UsdTransform2d" ],
	[ "Primvar Reader/Int", "UsdPrimvarReader_int" ],
	[ "Primvar Reader/Float", "UsdPrimvarReader_float" ],
	[ "Primvar Reader/Float2", "UsdPrimvarReader_float2" ],
	[ "Primvar Reader/Float3", "UsdPrimvarReader_float3" ],
	[ "Primvar Reader/Float4", "UsdPrimvarReader_float4" ],
	[ "Primvar Reader/String", "UsdPrimvarReader_string" ],
	[ "Primvar Reader/Point", "UsdPrimvarReader_point" ],
	[ "Primvar Reader/Vector", "UsdPrimvarReader_vector" ],
	[ "Primvar Reader/Normal", "UsdPrimvarReader_normal" ],
] :
	nodeMenu.append( "/USD/Shader/{}".format( menuPath ), functools.partial( __usdShaderCreator, shader ), searchText = shader )

def __usdLightCreator( lightType ) :

	light = GafferUSD.USDLight( name = lightType )
	light["name"].setValue( lightType[0].lower() + lightType[1:] )

	if lightType == "SpotLight" :
		# There's no such thing as a SpotLight in USD, but it's convenient to provide
		# a shortcut for creating a light with a shaping cone.
		light.loadShader( "SphereLight" )
		light["parameters"]["shaping:cone:angle"]["enabled"].setValue( True )
	else :
		light.loadShader( lightType )

	return light

if os.environ.get( "GAFFERUSD_HIDE_LIGHT_UI", "" ) != "1" :
	for lightType in [
		"DistantLight", "DiskLight", "RectLight", "SphereLight", "CylinderLight", "DomeLight", "SpotLight"
	] :
		nodeMenu.append( "/USD/Light/{}".format( IECore.CamelCase.toSpaced( lightType ) ), functools.partial( __usdLightCreator, lightType ), searchText = lightType )
	nodeMenu.append( "/USD/Light/Mesh Light", GafferUSD.USDMeshLight, searchText = "MeshLight" )

nodeMenu.append( "/USD/Attributes", GafferUSD.USDAttributes, searchText = "USDAttributes" )
nodeMenu.append( "/USD/Layer Writer", GafferUSD.USDLayerWriter, searchText = "USDLayerWriter" )
nodeMenu.append( "/USD/Promote Instances", GafferUSD.PromotePointInstances, searchText = "PromotePointInstances" )

# Dispatch nodes

import GafferDispatch
import GafferDispatchUI

nodeMenu.append( "/Dispatch/System Command", GafferDispatch.SystemCommand, searchText = "SystemCommand" )
nodeMenu.append( "/Dispatch/Python Command", GafferDispatch.PythonCommand, searchText = "PythonCommand" )
nodeMenu.append( "/Dispatch/Task List", GafferDispatch.TaskList, searchText = "TaskList" )
nodeMenu.append( "/Dispatch/Wedge", GafferDispatch.Wedge )
nodeMenu.append( "/Dispatch/Frame Mask", GafferDispatch.FrameMask, searchText = "FrameMask" )
nodeMenu.append( "/Dispatch/Local Dispatcher", GafferDispatch.LocalDispatcher, searchText = "LocalDispatcher" )
nodeMenu.append( "/Dispatch/Delete Files", GafferDispatch.DeleteFiles, searchText = "DeleteFiles" )
nodeMenu.append( "/Dispatch/Copy Files", GafferDispatch.CopyFiles, searchText = "CopyFiles" )
nodeMenu.append( "/Dispatch/Rename Files", GafferDispatch.RenameFiles, searchText = "RenameFiles" )

# ML nodes

if os.environ.get( "ONNX_ROOT" ) and moduleSearchPath.find( "GafferML" ) :

	import GafferML
	import GafferMLUI

	nodeMenu.append( "/ML/Data To Tensor", GafferML.DataToTensor, searchText = "DataToTensor" )
	nodeMenu.append( "/ML/Image To Tensor", GafferML.ImageToTensor, searchText = "ImageToTensor" )
	nodeMenu.append( "/ML/Tensor To Image", GafferML.TensorToImage, searchText = "TensorToImage" )
	nodeMenu.append( "/ML/Inference", GafferML.Inference, searchText = "Inference" )
	nodeMenu.append( "/ML/Tensor To Mesh", GafferML.TensorToMesh, searchText = "TensorToMesh" )

# OFX nodes

if os.environ.get( "OFX_ROOT" ) and moduleSearchPath.find( "GafferOFX" ) :

	import GafferOFX
	import GafferOFXUI

	# Call `findOFXPlugins` if it hasn't been called yet.
	plugins = GafferOFX.Host.pluginIDs()
	if not plugins :
		GafferOFX.Host.findOFXPlugins()
		plugins = GafferOFX.Host.pluginIDs()

	def __ofxPluginLabel( pluginId ) :
		label = pluginId.rsplit( ".", 1 )[-1]
		label = re.sub( r"(?<=[a-z])(?=[A-Z])", " ", label )
		label = re.sub( r"(?<=[A-Z])(?=[A-Z][a-z])", " ", label )
		label = label.replace( "Plugin", "" ).replace( "Ofx", "" ).strip()
		return label if label else pluginId

	def __ofxNodeCreator( nodeName, pluginId ) :
		node = GafferOFX.OFXImageNode( nodeName )
		node["pluginId"].setValue( pluginId )
		if not node.createPluginInstance() :
			IECore.msg(
				IECore.Msg.Level.Error, "GafferOFX",
				f"Unable to create instance for OFX plugin \"{pluginId}\""
			)
			return None
		return node

	if plugins :
		bundles = GafferOFX.Host.pluginBundles()
		byBundle = {}
		for pluginId in plugins :
			bundleName = bundles.get( pluginId, "" )
			if not bundleName :
				bundleName = "Other"
			byBundle.setdefault( bundleName, [] ).append( pluginId )
		for bundleName in sorted( byBundle ) :
			pluginIds = byBundle[bundleName]
			if len( pluginIds ) == 1 :
				pluginId = pluginIds[0]
				label = __ofxPluginLabel( pluginId )
				nodeName = pluginId.rsplit( ".", 1 )[-1]
				nodeMenu.append(
					"/OFX/" + label,
					functools.partial( __ofxNodeCreator, nodeName, pluginId ),
					searchText = label,
				)
			else :
				for pluginId in sorted( pluginIds ) :
					label = __ofxPluginLabel( pluginId )
					nodeName = pluginId.rsplit( ".", 1 )[-1]
					parts = pluginId.split( "." )
					if len( parts ) >= 4 :
						category = parts[-2]
						categoryLabel = re.sub( r"(?<=[a-z])(?=[A-Z])", " ", category )
						categoryLabel = re.sub( r"(?<=[A-Z])(?=[A-Z][a-z])", " ", categoryLabel )
						menuPath = "/OFX/" + bundleName + "/" + categoryLabel + "/" + label
					else :
						menuPath = "/OFX/" + bundleName + "/" + label
					nodeMenu.append(
						menuPath,
						functools.partial( __ofxNodeCreator, nodeName, pluginId ),
						searchText = label,
					)
		nodeMenu.definition().append( "/OFX/__Divider__", { "divider" : True } )

	nodeMenu.append( "/OFX/Custom OFXNode...", GafferOFX.OFXImageNode, searchText = "OFXImageNode" )

# Utility nodes

nodeMenu.append( "/Utility/Expression", Gaffer.Expression )
nodeMenu.append( "/Utility/Node", Gaffer.Node )
nodeMenu.append( "/Utility/Random", Gaffer.Random )
nodeMenu.append( "/Utility/RandomChoice", Gaffer.RandomChoice )
nodeMenu.append( "/Utility/Box", GafferUI.BoxUI.nodeMenuCreateCommand )
nodeMenu.append( "/Utility/BoxIn", Gaffer.BoxIn )
nodeMenu.append( "/Utility/BoxOut", Gaffer.BoxOut )
nodeMenu.append( "/Utility/Edit Scope", Gaffer.EditScope, searchText = "EditScope" )
nodeMenu.append( "/Utility/Reference", GafferUI.ReferenceUI.nodeMenuCreateCommand )
nodeMenu.definition().append( "/Utility/Backdrop", { "command" : GafferUI.BackdropUI.nodeMenuCreateCommand } )
nodeMenu.append( "/Utility/Dot", Gaffer.Dot )
nodeMenu.append( "/Utility/Switch", Gaffer.Switch )
nodeMenu.append( "/Utility/Name Switch", Gaffer.NameSwitch, searchText = "NameSwitch" )
nodeMenu.append( "/Utility/Context Variables", Gaffer.ContextVariables, searchText = "ContextVariables" )
nodeMenu.append( "/Utility/Context Variable Tweaks", Gaffer.ContextVariableTweaks, searchText = "ContextVariableTweaks" )
nodeMenu.append( "/Utility/Delete Context Variables", Gaffer.DeleteContextVariables, searchText = "DeleteContextVariables" )
nodeMenu.append( "/Utility/Time Warp", Gaffer.TimeWarp, searchText = "TimeWarp" )
nodeMenu.append( "/Utility/Spreadsheet", Gaffer.Spreadsheet )
nodeMenu.append( "/Utility/Context Query", Gaffer.ContextQuery, searchText = "ContextQuery" )
nodeMenu.append( "/Utility/Collect", Gaffer.Collect )
nodeMenu.append( "/Utility/Pattern Match", Gaffer.PatternMatch, searchText = "PatternMatch" )
nodeMenu.append( "/Utility/File List", GafferDispatch.FileList, searchText = "FileList" )
nodeMenu.append( "/Utility/Data Store", Gaffer.DataStore, searchText = "DataStore" )

## Miscellaneous UI
###########################################################################

GafferUI.DotUI.connect( application.root() )

import GafferTractor
import GafferTractorUI

with IECore.IgnoredExceptions( ImportError ) :
	# Raises if Tractor not available, thus avoiding adding the TractorDispatcher
	# to the menus.
	GafferTractor.tractorAPI()
	nodeMenu.append( "/Dispatch/Tractor Dispatcher", GafferTractor.TractorDispatcher, searchText = "TractorDispatcher" )

import GafferFlamenco
import GafferFlamencoUI

nodeMenu.append( "/Dispatch/Flamenco Dispatcher", GafferFlamenco.FlamencoDispatcher, searchText = "FlamencoDispatcher" )

GafferDispatchUI.DispatcherUI.appendMenuDefinitions( scriptWindowMenu, "/Tools/Dispatch" )

## Metadata cleanup
###########################################################################

## \todo This shouldn't be necessary forever, since we've fixed the
# problems that caused redundant metadata to be produced in the first
# place. Remove the menu item when it is no longer needed.

def __removeRedundantMetadata( menu ) :

	script = menu.ancestor( GafferUI.ScriptWindow ).scriptNode()
	with Gaffer.UndoScope( script ) :
		Gaffer.MetadataAlgo.deregisterRedundantValues( script )

def __removeRedundantMetadataActive( menu ) :

	script = menu.ancestor( GafferUI.ScriptWindow ).scriptNode()
	return not Gaffer.MetadataAlgo.readOnly( script )

scriptWindowMenu.append(
	"/Tools/Metadata/Clean Up",
	{
		"command" : __removeRedundantMetadata,
		"active" : __removeRedundantMetadataActive,
		"description" : "Optimises file size by removing redundant node metadata."
	}
)
