##########################################################################
#
#  Copyright (c) 2025, Cinesite VFX Ltd. All rights reserved.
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

import GafferSceneUI
from . import _GafferVDBUI

import IECoreVDB

import functools

def __fieldMinValue( objectPlug, fieldName ) :

	return _GafferVDBUI._fieldMinMaxValue( objectPlug, fieldName )["min"]

def __fieldMaxValue( objectPlug, fieldName ) :

	return _GafferVDBUI._fieldMinMaxValue( objectPlug, fieldName )["max"]

def __vdbInspectors( scene, editScope ) :

	result = []

	vdb = scene["object"].getValue()
	if not isinstance( vdb, IECoreVDB.VDBObject ) :
		return result

	for fieldName in sorted( vdb.fieldNames() ) :

		# All our inspectors use C++ functions provided by `GafferVDBUIModule.cpp`. We don't
		# expose `vdb.readableField()` because it cannot be guaranteed const in Python.
		# Using `vdb.writableField()` would mark the fields as modified, causing `vdb.fileName()`
		# to return empty-string. Which in turn would make rendering less efficient than necessary.
		#
		# We can't register the inspectors from C++, because no C++ API for doing that has
		# been exposed yet.

		result.extend( [
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Value Type",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( _GafferVDBUI._fieldValueType, fieldName = fieldName ) )
			),
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Min Value",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( __fieldMinValue, fieldName = fieldName ) )
			),
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Max Value",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( __fieldMaxValue, fieldName = fieldName ) )
			),
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Active Voxels",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( _GafferVDBUI._fieldActiveVoxels, fieldName = fieldName ) )
			),
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Voxel Bound",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( _GafferVDBUI._fieldVoxelBound, fieldName = fieldName ) )
			),
			GafferSceneUI.SceneInspector.Inspection(
				f"Fields/{fieldName}/Memory Usage",
				GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( _GafferVDBUI._fieldMemoryUsage, fieldName = fieldName ) )
			),
		] )

		for key in sorted( _GafferVDBUI._fieldMetadataNames( scene["object"], fieldName ) ) :
			result.append(
				GafferSceneUI.SceneInspector.Inspection(
					f"Fields/{fieldName}/Metadata/{key}",
					GafferSceneUI.Private.BasicInspector( scene["object"], editScope, functools.partial( _GafferVDBUI._fieldMetadata, fieldName = fieldName, metadataName = key ) )
				)
			)

	return result

GafferSceneUI.SceneInspector.registerInspectors( "Location/Object", __vdbInspectors )
