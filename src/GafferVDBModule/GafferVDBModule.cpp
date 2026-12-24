//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2017, Image Engine Design. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//      * Redistributions of source code must retain the above
//        copyright notice, this list of conditions and the following
//        disclaimer.
//
//      * Redistributions in binary form must reproduce the above
//        copyright notice, this list of conditions and the following
//        disclaimer in the documentation and/or other materials provided with
//        the distribution.
//
//      * Neither the name of Image Engine Design nor the names of
//        any other contributors to this software may be used to endorse or
//        promote products derived from this software without specific prior
//        written permission.
//
//  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
//  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
//  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
//  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
//  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
//  NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////

#include "boost/python.hpp"

#include "GafferVDB/DeleteFields.h"
#include "GafferVDB/LevelSetOffset.h"
#include "GafferVDB/LevelSetSmooth.h"
#include "GafferVDB/LevelSetToMesh.h"
#include "GafferVDB/MeshToLevelSet.h"
#include "GafferVDB/PointsFieldToPoints.h"
#include "GafferVDB/PointsToLevelSet.h"
#include "GafferVDB/VolumeScatter.h"
#include "GafferVDB/SphereLevelSet.h"
#include "GafferBindings/DependencyNodeBinding.h"

using namespace boost::python;
using namespace GafferVDB;

BOOST_PYTHON_MODULE( _GafferVDB )
{

	GafferBindings::DependencyNodeClass<MeshToLevelSet>();
	GafferBindings::DependencyNodeClass<LevelSetToMesh>();
	GafferBindings::DependencyNodeClass<LevelSetOffset>();
	GafferBindings::DependencyNodeClass<PointsFieldToPoints>();
	GafferBindings::DependencyNodeClass<SphereLevelSet>();
	GafferBindings::DependencyNodeClass<PointsToLevelSet>();
	GafferBindings::DependencyNodeClass<VolumeScatter>();

	{
		scope s = GafferBindings::DependencyNodeClass<DeleteFields>();
		enum_<DeleteFields::Mode>( "Mode" )
			.value( "Keep", DeleteFields::Keep )
			.value( "Delete", DeleteFields::Delete )
		;
	}

	{
		scope s = GafferBindings::DependencyNodeClass<LevelSetSmooth>();
		enum_<LevelSetSmooth::Mode>( "Mode" )
			.value( "Box", LevelSetSmooth::Mode::Box )
			.value( "Gaussian", LevelSetSmooth::Mode::Gaussian )
			.value( "Median", LevelSetSmooth::Mode::Median )
			.value( "MeanCurvature", LevelSetSmooth::Mode::MeanCurvature )
			.value( "Laplacian", LevelSetSmooth::Mode::Laplacian )
			.value( "Fillet", LevelSetSmooth::Mode::Fillet )
		;
	}

}
