//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Cinesite VFX Ltd. All rights reserved.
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
//      * Neither the name of John Haddon nor the names of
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

#include "GafferScene/Private/PointInstancerAlgo.h"

#include "GafferScene/SceneAlgo.h"

#include "IECore/DataAlgo.h"
#include "IECore/NullObject.h"

#include "Imath/ImathMatrixAlgo.h"

#include "tbb/blocked_range2d.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace std;
using namespace Imath;
using namespace IECore;
using namespace IECoreScene;
using namespace Gaffer;
using namespace GafferScene;

ScenePlug::ScenePath Private::PointInstancerAlgo::fullPrototypePath( const std::string &prototypePath, const ScenePlug::ScenePath &pointInstancerPath )
{
	if( prototypePath.empty() )
	{
		throw IECore::Exception( "Prototype path empty" );
	}

	if( prototypePath[0] == '/' )
	{
		return ScenePlug::stringToPath( prototypePath );
	}
	else
	{
		ScenePlug::ScenePath result;
		if( prototypePath[0] == '.' && prototypePath.size() >= 2 && prototypePath[1] == '/' )
		{
			ScenePlug::stringToPath( prototypePath.substr( 2 ), result );
		}
		else
		{
			ScenePlug::stringToPath( prototypePath, result );
		}
		result.insert( result.begin(), pointInstancerPath.begin(), pointInstancerPath.end() );
		return result;
	}
}

IECore::MurmurHash Private::PointInstancerAlgo::prototypesHash( const ScenePlug *scene )
{
	MurmurHash result;
	ConstObjectPtr object = scene->objectPlug()->getValue();
	auto pointInstancer = runTimeCast<const PointInstancer>( object.get() );
	if( !pointInstancer )
	{
		return result;
	}

	auto prototypePaths = pointInstancer->getPrototypes();
	if( !prototypePaths )
	{
		return result;
	}

	const auto &currentPath = Context::current()->get<ScenePlug::ScenePath>( ScenePlug::scenePathContextName );

	const ThreadState &threadState = ThreadState::current();
	tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

	using PrototypeRange = tbb::blocked_range<PrimitiveVariable::IndexedView<string>::Iterator>;

	return tbb::parallel_deterministic_reduce(

		PrototypeRange( prototypePaths.begin(), prototypePaths.end() ),
		MurmurHash(),

		[&] ( const PrototypeRange &range, MurmurHash hash )
		{
			Context::EditableScope scope( threadState );
			for( auto it = range.begin(); it != range.end(); ++it )
			{
				auto fullPath = fullPrototypePath( *it, currentPath );
				if( scene->exists( fullPath ) )
				{
					hash.append( SceneAlgo::hierarchyHash( scene, fullPath ) );
				}
			}
			return hash;
		},

		[] ( MurmurHash x, const MurmurHash &y ) {
			x.append( y );
			return x;
		},

		tbb::simple_partitioner(),
		taskGroupContext
	);
}

std::vector<IECoreScenePreview::Renderer::Prototype> Private::PointInstancerAlgo::prototypes( const IECoreScene::PointInstancer *instancer, const RendererAlgo::RenderOptions &renderOptions, const ScenePlug *scene, IECoreScenePreview::Renderer *renderer )
{
	auto prototypePaths = instancer->getPrototypes();
	if( !prototypePaths )
	{
		return {};
	}

	std::vector<IECoreScenePreview::Renderer::Prototype> result;
	result.resize( prototypePaths.size() );

	const auto &currentPath = Context::current()->get<ScenePlug::ScenePath>( ScenePlug::scenePathContextName );
	const ThreadState &threadState = ThreadState::current();
	tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

	tbb::parallel_for(

		tbb::blocked_range<size_t>( 0, prototypePaths.size() ),

		[&]( const tbb::blocked_range<size_t> &r )
		{
			ScenePlug::PathScope prototypeScope( threadState );
			IECoreScenePreview::Renderer::SampleTimes sampleTimes;

			for( size_t prototypeIndex = r.begin(); prototypeIndex != r.end(); ++prototypeIndex )
			{
				// \todo : This call is unnecessary, it could just be a ScenePlug::stringToPath(), since the
				// prototypesPaths must come from flatten(), which will already have made the paths absolute.
				auto fullPath = fullPrototypePath( prototypePaths[prototypeIndex], currentPath );
				prototypeScope.setPath( &fullPath );
				if( !scene->existsPlug()->getValue() )
				{
					IECore::msg(
						IECore::Msg::Warning, "PointInstancer", "Prototype `{}` does not exist for instancer `{}`.",
						ScenePlug::pathToString( fullPath ), ScenePlug::pathToString( currentPath )
					);
					continue;
				}

				ConstCompoundObjectPtr rootAttributes = scene->fullAttributes( fullPath );

				IECoreScenePreview::Renderer::Prototype &prototype = result[prototypeIndex];

				deformationMotionTimes( renderOptions, rootAttributes.get(), prototype.times );
				auto sampledObject = GafferScene::Private::RendererAlgo::objectSamples( scene->objectPlug(), prototype.times );
				prototype.samples = sampledObject->samples;
				prototype.times = sampledObject->sampleTimes;
				prototype.attributes = renderer->attributes( rootAttributes.get() );
			}

		},

		taskGroupContext
	);


	return result;
}

namespace
{

// Sentinel to indicate a point has been hidden.
const size_t g_hiddenPointOffset = std::numeric_limits<size_t>::max();

struct PrototypeLocation
{
	Imath::M44f transform;
	int index = 0;
};

// When storing the data associated with a prototype, we split it into "chunks", where everything within a
// chunk is required to have a matching set of primitive variable overrides. If a prototype contains a
// mixture of nested instancers with different primitive variables overridden, or nested instancers and
// basic locations with no primitive variable overrides, then flattenedPrototype() will return multiple chunks

// Type used to identify if things use the same primvars, and belong in the same chunk
using PrimVarsMatchKey = IECore::MurmurHash;

PrimVarsMatchKey primVarsMatchKey( const IECoreScene::PrimitiveVariableMap &primVarMap )
{
	PrimVarsMatchKey result;
	for( auto &[ name, var ] : primVarMap )
	{
		result.append( name );
	}
	return result;
}

// All the data we need for a prototype, in a flattened form - a list of locations with transforms and
// indexes into a prototypeRoots list. primVarOverrides will be set if the locations come from a nested
// instancer with primvar overrides.
struct FlattenedPrototypeChunk
{
	std::vector<PrototypeLocation> locations;
	std::vector<ScenePlug::ScenePath> prototypeRoots;
	IECoreScene::PrimitiveVariableMap primVarOverrides;
};

using FlattenedPrototype = std::map< PrimVarsMatchKey, std::unique_ptr<FlattenedPrototypeChunk> >;

M44f flattenedTransform( const ScenePlug *scene, ScenePlug::ScenePath path, size_t rootPathSize )
{
	ScenePlug::PathScope pathScope( Context::current() );

	Imath::M44f result;
	while( path.size() >= rootPathSize )
	{
		pathScope.setPath( &path );
		result = result * scene->transformPlug()->getValue();
		path.pop_back();
	}

	return result;
}

const IECore::InternedString g_sceneVisible( "scene:visible" );

// Declare this function up top so we can call it recursively when processing nested instancers.
FlattenedPrototype flattenedPrototype(
	const Private::RendererAlgo::RenderOptions &renderOptions, const ScenePlug *scene,
	const ScenePlug::ScenePath &fullRootPath
);

// This data is needed during a flattening operation - the pointOffsets index from each instance into
// it's range in the flattened elements. This intermediate data is returned by getFlatteningInfo(), and
// used by flatten() and flattenedNestedInstancer()
struct FlatteningInfoChunk
{
	std::vector< std::unique_ptr<FlattenedPrototypeChunk > > flattenedPrototypes;
	std::vector< ScenePlug::ScenePath > flattenedPrototypeRoots;
	vector<size_t> pointOffsets;
	size_t numFlattenedPoints = 0;
};

using FlatteningInfo = std::map< PrimVarsMatchKey, std::unique_ptr<FlatteningInfoChunk> >;

FlatteningInfo getFlatteningInfo(
	const IECoreScene::PointInstancer *instancer,
	const Private::RendererAlgo::RenderOptions &renderOptions,
	const ScenePlug *scene, const ScenePlug::ScenePath &instancerPath
)
{
	FlatteningInfo results;

	auto prototypePaths = instancer->getPrototypes();
	auto prototypeIndex = instancer->getPrototypeIndex();
	if( !prototypePaths || !prototypeIndex )
	{
		// Leave everything empty if the source instancer is empty
		return results;
	}

	// For each prototype, get a flattened list of descendant locations
	// with non-empty objects.
	std::vector< FlattenedPrototype > flattenedPrototypes( prototypePaths.size() );

	const ThreadState &threadState = ThreadState::current();
	tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

	tbb::parallel_for(

		tbb::blocked_range<size_t>( 0, prototypePaths.size() ),

		[&]( const tbb::blocked_range<size_t> &r )
		{
			ScenePlug::PathScope prototypeScope( threadState );

			for( size_t prototypeIndex = r.begin(); prototypeIndex != r.end(); ++prototypeIndex )
			{
				auto fullPath = GafferScene::Private::PointInstancerAlgo::fullPrototypePath( prototypePaths[prototypeIndex], instancerPath );
				prototypeScope.setPath( &fullPath );
				if( !scene->existsPlug()->getValue() )
				{
					IECore::msg(
						IECore::Msg::Warning, "PointInstancer", "Prototype `{}` does not exist for instancer `{}`.",
						ScenePlug::pathToString( fullPath ), ScenePlug::pathToString( instancerPath )
					);
					continue;
				}

				flattenedPrototypes[prototypeIndex] = flattenedPrototype( renderOptions, scene, fullPath );
			}

		},

		taskGroupContext
	);

	// Each flattened prototype may have multiple chunks to handle different prim var sets. We will
	// need to flatten the ones with matching prim var sets together. Start by collecting a list of
	// the possible prim var sets we're using.
	std::set< PrimVarsMatchKey > usedVarSetKeys;
	for( auto &flattenedPrototype : flattenedPrototypes )
	{
		for( auto &[ key, prototypeChunk ] : flattenedPrototype )
		{
			usedVarSetKeys.insert( key );
		}
	}

	PointInstancer::VisibilityQuery visibilityQuery( *instancer );

	// For each prim var set, create a result that will allow us to take all the elements from
	// prototypes with matching prim vars.
	for( const PrimVarsMatchKey &curVarSetKey : usedVarSetKeys )
	{
		std::unique_ptr<FlatteningInfoChunk> curResult = std::make_unique<FlatteningInfoChunk>();

		curResult->flattenedPrototypes.reserve( flattenedPrototypes.size() );
		std::vector<ScenePlug::ScenePath> &curFlattenedPrototypeRoots = curResult->flattenedPrototypeRoots;

		// Combine prototype roots into global list
		for( auto &flattenedPrototypesForVars : flattenedPrototypes )
		{
			auto it = flattenedPrototypesForVars.find( curVarSetKey );
			if( it == flattenedPrototypesForVars.end() )
			{
				curResult->flattenedPrototypes.push_back( nullptr );
				continue;
			}

			std::unique_ptr<FlattenedPrototypeChunk> prototypeForThisVarSet = std::move( it->second );

			for( auto &location : prototypeForThisVarSet->locations )
			{
				location.index += curFlattenedPrototypeRoots.size();
			}

			curFlattenedPrototypeRoots.insert(
				curFlattenedPrototypeRoots.end(),
				prototypeForThisVarSet->prototypeRoots.begin(), prototypeForThisVarSet->prototypeRoots.end()
			);

			curResult->flattenedPrototypes.push_back( std::move( prototypeForThisVarSet ) );
		}

		// Figure out how many points we'll have after flattening and allocate
		// vertex data for them. Also calculate per-point offsets into the data so
		// we can fill it in parallel.

		curResult->pointOffsets.reserve( prototypeIndex.size() );
		size_t numFlattenedPoints = 0;
		for( size_t pointIndex = 0; pointIndex < prototypeIndex.size(); ++pointIndex )
		{
			int protoIndex = prototypeIndex[pointIndex];
			if(
				protoIndex >= 0 && (size_t)protoIndex < flattenedPrototypes.size() &&
				curResult->flattenedPrototypes[protoIndex] &&
				visibilityQuery.visible( pointIndex )
			)
			{
				curResult->pointOffsets.push_back( numFlattenedPoints );
				numFlattenedPoints += curResult->flattenedPrototypes[protoIndex]->locations.size();
			}
			else
			{
				curResult->pointOffsets.push_back( g_hiddenPointOffset );
			}
		}

		curResult->numFlattenedPoints = numFlattenedPoints;

		if( numFlattenedPoints > 0 )
		{
			results.try_emplace( curVarSetKey, std::move( curResult ) );
		}
	}

	return results;
}

IECore::DataPtr createFlattenedPrimitiveVariableData( const PrimitiveVariable &primitiveVariable, size_t flattenedSize )
{
	IECore::DataPtr result;
	IECore::dispatch(

		primitiveVariable.data.get(),

		[&]( auto typedData ) -> void {

			using DataType = remove_const_t<remove_pointer_t<decltype( typedData )>>;

			if constexpr( TypeTraits::IsVectorTypedData<DataType>::value )
			{
				typename DataType::Ptr flattenedData = new DataType;
				flattenedData->writable().resize( flattenedSize );
				if constexpr( TypeTraits::IsGeometricTypedData<DataType>::value )
				{
					flattenedData->setInterpretation( typedData->getInterpretation() );
				}
				result = flattenedData;
			}
		}

	);
	return result;
}


// \todo : Copied from TweakPlug.cpp, probably ought to be centralized someewhere
template< typename T>
bool constexpr hasZeroConstructor()
{
	// Some types, like V3f and Color3f, won't default initialize unless we explicitly
	// pass 0 to the constructor. Other types don't have a constructor that accepts 0,
	// so we need to distinguish the two somehow. Currently, I'm using a blacklist of
	// types that don't need to be initialized to zero ... my rationale is that if a new
	// type is added, I would rather get a compile error than get uninitialized memory.
	return !(
		IECore::TypeTraits::IsBox< T >::value ||
		IECore::TypeTraits::IsMatrix< T >::value ||
		IECore::TypeTraits::IsQuat< T >::value ||
		std::is_same_v< T, IECore::InternedString > ||
		std::is_same_v< T, std::string >
	);
}

// Fill out the primvars for a flattened instancer, based on primvars coming from the instancer and/or
// the prototypes
template<class GetPrototypeFunctor>
void fillPrimVars(
	const IECoreScene::PointInstancer *instancer,
	const size_t numSources,
	GetPrototypeFunctor &&getSource,
	const vector<size_t> &pointOffsets,
	const size_t numFlattenedPoints,
	PrimitiveVariableMap &resultMap
)
{
	// List of variables we need to operate on
	std::set<InternedString> procVars;

	// To save the caller having to explicitly pass in a variable map, we find the prim vars used by the
	// prototypes by finding the first valid prototype.
	const PrimitiveVariableMap *firstValidPrimVars = nullptr;
	for( size_t i = 0; i < numSources; i++ )
	{
		if( pointOffsets[i] == g_hiddenPointOffset )
		{
			continue;
		}

		auto [ sourcePrimVars, sourceSize ] = getSource( i );
		if( sourcePrimVars )
		{
			firstValidPrimVars = sourcePrimVars;
			break;
		}
	}

	// Every chunk must have at least one prototype in it ( because getFlatteningInfo discards chunks with
	// nothing in them )
	assert( firstValidPrimVars );

	// Every prototype in the current chunk is required to have the same prim vars, so we can just take
	// the prim vars from the first one.
	for( const auto &[name, primitiveVariable] : *firstValidPrimVars )
	{
		if( !(
			primitiveVariable.interpolation == PrimitiveVariable::Interpolation::Vertex ||
			primitiveVariable.interpolation == PrimitiveVariable::Interpolation::Varying
		) )
		{
			continue;
		}

		IECore::DataPtr data = createFlattenedPrimitiveVariableData( primitiveVariable, numFlattenedPoints );
		if( data )
		{
			procVars.insert( name );
			resultMap[name] = PrimitiveVariable( primitiveVariable.interpolation, data );
		}
	}

	if( instancer )
	{
		// If there is an instancer provided, the prim var values it provides for each point are the base
		// ( and in case of a type conflict, we take the types from the instancer ).
		for( const auto &[name, primitiveVariable] : instancer->instanceAttributes() )
		{
			IECore::DataPtr data = createFlattenedPrimitiveVariableData( primitiveVariable, numFlattenedPoints );
			if( data )
			{
				procVars.insert( name );
				resultMap[name] = PrimitiveVariable( primitiveVariable.interpolation, data );
			}
		}
	}

	tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

	std::mutex warningMutex;
	std::string warning;
	std::vector<InternedString> procVarsOrdered;
	procVarsOrdered.insert( procVarsOrdered.end(), procVars.begin(), procVars.end() );

	tbb::parallel_for(

		// We use a simple partitioner and set an explicit grain size to guarantee that each task operates
		// on just one primvar, and the length of data in that primvar it operates on should give us about
		// one task per thread.
		tbb::blocked_range2d<size_t, size_t>(
			0, procVarsOrdered.size(), 1,
			0, numSources, ( numSources * procVarsOrdered.size() ) / tbb::this_task_arena::max_concurrency() + 1
		),

		[&]( const tbb::blocked_range2d<size_t, size_t> &r )
		{
			// We use a simple_partitioner so that every task deals with just one primvar
			assert( r.rows().end() == r.rows().begin() + 1 );

			const IECore::InternedString &varName = procVarsOrdered[ r.rows().begin() ];

			Data *resultData = IECore::runTimeCast<Data>( resultMap.find( varName )->second.data.get() );
			assert( resultData );

			IECore::dispatch(

				resultData,

				[&]( auto typedResultData ) -> void {

					using DataType = remove_const_t<remove_pointer_t<decltype( typedResultData )>>;

					if constexpr( TypeTraits::IsVectorTypedData<DataType>::value )
					{
						auto &result = typedResultData->writable();

						std::optional<PrimitiveVariable::IndexedView<typename DataType::ValueType::value_type>> sourceIndexedView;
						if( instancer )
						{
							sourceIndexedView = instancer->variableIndexedView<DataType>(
								varName, PrimitiveVariable::Interpolation::Vertex, false
							);

							if( !sourceIndexedView )
							{
								sourceIndexedView = instancer->variableIndexedView<DataType>(
									varName, PrimitiveVariable::Interpolation::Varying, false
								);
							}
						}

						// TODO - it would be easy to deal with std::vector<bool> here - we could just
						// set the range to be 0 .. numProtoypes if r.cols.begin() == 0, and otherwise exit.
						// That would give us single threaded processing of bools, avoiding the errors from
						// the packing of them not being compatible with multiple threads writing at once.
						// Performance hit wouldn't even really be that bad, because they would still be processed
						// in parallel with any other primvars. Or alternatively I guess it would probably work
						// if we just forced the chunk size to be a multiple of 64? But we're probably not supposed
						// to rely on that.
						for( size_t pointIndex = r.cols().begin(); pointIndex < r.cols().end(); ++pointIndex )
						{
							if( pointOffsets[pointIndex] == g_hiddenPointOffset )
							{
								continue;
							}

							size_t flattenedIndex = pointOffsets[pointIndex];

							const auto [ sourcePrimVars, sourceSize ] = getSource( pointIndex );

							// If flattenedIndex is valid, we must have a source.
							assert( sourcePrimVars );

							if( sourcePrimVars->size() )
							{
								const auto nestedPrimVar = sourcePrimVars->find( varName );
								if(
									nestedPrimVar != sourcePrimVars->end() && (
										nestedPrimVar->second.interpolation == PrimitiveVariable::Interpolation::Vertex ||
										nestedPrimVar->second.interpolation == PrimitiveVariable::Interpolation::Varying
									)
								)
								{
									const DataType* typedNestedData = IECore::runTimeCast<DataType>(
										nestedPrimVar->second.data.get()
									);
									if( typedNestedData )
									{
										const auto &nested = typedNestedData->readable();
										std::copy( nested.begin(), nested.end(), result.begin() + flattenedIndex );
										continue;
									}

									std::lock_guard warningLock( warningMutex );
									warning = fmt::format(
										"While flattening to render, data type mismatch for \"{}\" between \"{}\" and \"{}\"",
										varName, DataType::staticTypeName(), nestedPrimVar->second.data->typeName()
									);

									// Since we have mismatched data types, we can't use this primvar - we'll
									// just leave these elements set to default. There are some Imath types that
									// aren't initialized by default though, hasZeroConstructor will cover those
									// and make sure we don't leave things uninitialized.
									if constexpr( hasZeroConstructor< typename DataType::ValueType::value_type >() )
									{
										std::fill(
											result.begin() + flattenedIndex,
											result.begin() + flattenedIndex + sourceSize,
											typename DataType::ValueType::value_type( 0 )
										);
									}

									continue;
								}
							}

							// If we didn't find data from a nested instancer that overrides this primvar, then
							// every point in this range gets the value from sourceIndexedView

							// We only get here if the variable is being set by the prototype or by the instancer.
							if( !sourceIndexedView )
							{
								// The only way I can think of this happening is setting up a prim var on the
								// parent instancer with the wrong iterpolation, and overriding it in a nested
								// instancer.
								throw IECore::Exception( fmt::format(
									"Corrupted primitive variable \"{}\"", varName
								) );
							}

							std::fill(
								result.begin() + flattenedIndex,
								result.begin() + flattenedIndex + sourceSize,
								(*sourceIndexedView)[pointIndex]
							);
						}
					}
				}
			);
		},

		tbb::simple_partitioner(),
		taskGroupContext
	);

	if( warning.size() )
	{
		IECore::msg( IECore::Msg::Warning, "PointInstancer", warning );
	}
}

std::vector<std::unique_ptr<FlattenedPrototypeChunk>> flattenedNestedInstancer( const IECoreScene::PointInstancer *instancer, const Private::RendererAlgo::RenderOptions &renderOptions, const ScenePlug *scene, const ScenePlug::ScenePath &instancerPath )
{
	FlatteningInfo flatteningInfo = getFlatteningInfo( instancer, renderOptions, scene, instancerPath );

	std::vector< std::unique_ptr<FlattenedPrototypeChunk> > results;
	for( auto &[ key, flatteningPtr ] : flatteningInfo )
	{
		const FlatteningInfoChunk &flattening = *flatteningPtr;
		std::unique_ptr<FlattenedPrototypeChunk> result = std::make_unique<FlattenedPrototypeChunk>();

		// \todo : If we were clever, we could probably avoid a copy of these prototype roots - but it's probably
		// not the most crucial thing, and this is simpler.
		result->prototypeRoots = flattening.flattenedPrototypeRoots;

		result->locations.resize( flattening.numFlattenedPoints );

		// Fill the result, parallelising across points.

		PointInstancer::TransformQuery transformQuery( *instancer );

		auto prototypeIndex = instancer->getPrototypeIndex();

		tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

		tbb::parallel_for(

			tbb::blocked_range<size_t>( 0, prototypeIndex.size() ),

			[&]( const tbb::blocked_range<size_t> &r )
			{

				for( size_t pointIndex = r.begin(); pointIndex < r.end(); ++pointIndex )
				{
					if( flattening.pointOffsets[pointIndex] == g_hiddenPointOffset )
					{
						continue;
					}

					size_t flattenedPointIndex = flattening.pointOffsets[pointIndex];
					for( const auto &location : flattening.flattenedPrototypes[prototypeIndex[pointIndex]]->locations )
					{
						result->locations[flattenedPointIndex].index = location.index;
						result->locations[flattenedPointIndex].transform = location.transform * transformQuery.transform( pointIndex );

						flattenedPointIndex++;
					}
				}

			},

			taskGroupContext
		);

		fillPrimVars(
			instancer,
			prototypeIndex.size(),
			[&flattening, &prototypeIndex]( size_t i ) -> std::pair< const PrimitiveVariableMap*, size_t >
			{
				const FlattenedPrototypeChunk* flattenedPrototypeChunk = flattening.flattenedPrototypes[ prototypeIndex[i] ].get();
				return {
					flattenedPrototypeChunk ? &flattenedPrototypeChunk->primVarOverrides : nullptr,
					flattenedPrototypeChunk ? flattenedPrototypeChunk->locations.size() : 0
				};
			},
			flattening.pointOffsets, flattening.numFlattenedPoints, result->primVarOverrides
		);

		results.push_back( std::move( result ) );
	}

	return results;
}

FlattenedPrototype flattenedPrototype(
	const Private::RendererAlgo::RenderOptions &renderOptions, const ScenePlug *scene,
	const ScenePlug::ScenePath &fullRootPath
)
{
	std::mutex resultMutex;
	struct LocationResult
	{
		ScenePlug::ScenePath path;
		Imath::M44f transform;
		std::unique_ptr<FlattenedPrototypeChunk> nestedInstancer;
	};

	std::vector<LocationResult> intermediateResult;

	auto locationFunctor = [&]( const ScenePlug *scene, const ScenePlug::ScenePath &path ) {

		ConstCompoundObjectPtr localAttributes = scene->attributesPlug()->getValue();
		if( auto visible = localAttributes->member<BoolData>( g_sceneVisible ) )
		{
			if( !visible->readable() )
			{
				// Prune traversal.
				return false;
			}
		}

		ConstCompoundObjectPtr fullAttributes = scene->fullAttributes( path );
		ConstObjectPtr o = scene->objectPlug()->getValue();
		if( !renderOptions.purposeIncluded( fullAttributes.get() ) )
		{
			// Skip this object and continue traversal (purpose can be
			// overridden lower in the hierarchy to make the children visible
			// again).
			if( runTimeCast<const IECoreScene::PointInstancer>( o.get() ) )
			{
				// Unless this is in an instancer ... the rule that we don't visit the children
				// of instancers applies whether or not the instancer is included
				return false;
			}
			return true;
		}

		if( runTimeCast<const IECore::NullObject>( o.get() ) )
		{
			return true;
		}

		M44f flatTrans = flattenedTransform( scene, path, fullRootPath.size() );

		if( const IECoreScene::PointInstancer *nestedInstancer = runTimeCast<const IECoreScene::PointInstancer>( o.get() ) )
		{
			std::vector< std::unique_ptr<FlattenedPrototypeChunk> > nestedSections = flattenedNestedInstancer(
				nestedInstancer, renderOptions, scene, path
			);

			for( auto &nested : nestedSections )
			{
				for( PrototypeLocation &i : nested->locations )
				{
					i.transform = i.transform * flatTrans;
				}
			}

			std::lock_guard resultLock( resultMutex );

			for( auto &nested : nestedSections )
			{
				intermediateResult.push_back( {
					// This path isn't used for nested instancers, but we still need to set it to ensure
					// the sort can make the ordering consistent.
					path,
					M44f(),
					std::move( nested )
				} );
			}

			return false;
		}

		std::lock_guard resultLock( resultMutex );
		intermediateResult.push_back( {
			path,
			flatTrans,
			nullptr
		} );

		return true;

	};

	/// \todo It would be great to use `SceneAlgo::visitVisibleLocations()` here
	/// instead of managing visibility ourselves in `locationFunctor`. There are
	/// currently two obstacles to that :
	///
	/// 1. `visitVisibleLocations()` doesn't take a `root` argument.
	/// 2. `visitVisibleLocations()` constructs its own RenderOptions, and we
	///    have one already. And RenderOptions is currently private.
	///
	/// Maybe we can optionally pass the globals to `visitVisibleLocations()`
	/// and use that to construct the RenderOptions internally?
	SceneAlgo::parallelTraverse( scene, locationFunctor, fullRootPath );

	// `parallelTraverse()` doesn't guarantee order - sort so we
	// have a deterministic order for testing and debugging.
	std::sort(
		intermediateResult.begin(), intermediateResult.end(),
		[]( const LocationResult& a , const LocationResult& b ) {
			int l = std::min( a.path.size(), b.path.size() );
			for( int i = 0; i < l; i++ )
			{
				if( a.path[i] != b.path[i] )
				{
					return a.path[i].string() < b.path[i].string();
				}
			}
			return a.path.size() < b.path.size();
		}
	);

	// Now that we've sorted we can combine our intermediate results into the actual
	// output.

	FlattenedPrototype result;

	// For results that have prim var overrides, we need to accumulate all the prototypes that are
	// contributing to that result, so we can merge the prim var values
	std::map<PrimVarsMatchKey, std::vector<const FlattenedPrototypeChunk*> > contributorsToPrimVars;

	for( auto &i : intermediateResult )
	{
		PrimVarsMatchKey varsMatchKey;
		if( i.nestedInstancer )
		{
			varsMatchKey = primVarsMatchKey( i.nestedInstancer->primVarOverrides );
		}

		FlattenedPrototypeChunk *resultForCurrentVars;
		auto it = result.find( varsMatchKey );
		if( it != result.end() )
		{
			resultForCurrentVars = it->second.get();
		}
		else
		{
			resultForCurrentVars = result.emplace( varsMatchKey, std::make_unique<FlattenedPrototypeChunk>() ).first->second.get();
		}

		if( i.nestedInstancer )
		{
			if( i.nestedInstancer->primVarOverrides.size() )
			{
				contributorsToPrimVars.try_emplace( varsMatchKey ).first->second.push_back( i.nestedInstancer.get() );
			}

			for( auto &l : i.nestedInstancer->locations )
			{
				l.index += resultForCurrentVars->prototypeRoots.size();
			}

			resultForCurrentVars->locations.insert( resultForCurrentVars->locations.end(), i.nestedInstancer->locations.begin(),  i.nestedInstancer->locations.end() );
			resultForCurrentVars->prototypeRoots.insert( resultForCurrentVars->prototypeRoots.end(), i.nestedInstancer->prototypeRoots.begin(), i.nestedInstancer->prototypeRoots.end() );
		}
		else
		{
			resultForCurrentVars->locations.push_back( { i.transform, (int)resultForCurrentVars->prototypeRoots.size() } );
			resultForCurrentVars->prototypeRoots.push_back( i.path );
		}
	}


	vector<size_t> pointOffsets;

	for( auto &[ key, contributors ] : contributorsToPrimVars )
	{
		pointOffsets.resize( 0 );
		pointOffsets.reserve( contributors.size() );

		size_t numFlattenedPoints = 0;
		for( const auto &i : contributors )
		{
			pointOffsets.push_back( numFlattenedPoints );
			numFlattenedPoints += i->locations.size();
		}

		fillPrimVars(
			nullptr,
			contributors.size(),
			// \todo Remove "= contributors" once we're on C++20 with support for capturing structured bindings
			[&contributors = contributors]( size_t i ) -> std::pair< const PrimitiveVariableMap*, size_t >
			{
				return {
					contributors[i] ? &contributors[i]->primVarOverrides : nullptr,
					contributors[i] ? contributors[i]->locations.size() : 0
				};
			},
			pointOffsets, numFlattenedPoints, result.find( key )->second->primVarOverrides
		);
	}

	return result;
}

// Equivalent to Imath's `extractAndRemoveScalingAndShear()` followed by
// `extractQuat()`, but without aborting for zero scale.
void extractScaleAndOrientation( const M44f &m, V3f &scale, Quatf &orientation )
{
	V3f row[3] = {
		V3f( m[0][0], m[0][1], m[0][2] ),
		V3f( m[1][0], m[1][1], m[1][2] ),
		V3f( m[2][0], m[2][1], m[2][2] )
	};

	// Normalize by the largest coefficient first, to avoid loss of precision
	// (or underflow) in the `.length()` calls below when the matrix contains
	// very small values. We undo this at the end by scaling `scale` back up.
	float maxVal = 0.0f;
	for( int i = 0; i < 3; ++i )
	{
		for( int j = 0; j < 3; ++j )
		{
			maxVal = std::max( maxVal, std::abs( row[i][j] ) );
		}
	}

	if( maxVal > 0.0f )
	{
		row[0] /= maxVal;
		row[1] /= maxVal;
		row[2] /= maxVal;
	}

	// Compute X scale factor, and normalize first row.
	scale.x = row[0].length();
	const bool xScaleDegenerate = !Imath::checkForZeroScaleInRow( scale.x, row[0], /* exc = */ false );
	if( !xScaleDegenerate )
	{
		row[0] /= scale.x;
	}

	// Remove XY shear by making the second row orthogonal to the first, then
	// compute Y scale and normalize the second row.
	row[1] -= row[0].dot( row[1] ) * row[0];
	scale.y = row[1].length();
	const bool yScaleDegenerate = !Imath::checkForZeroScaleInRow( scale.y, row[1], /* exc = */ false );
	if( !yScaleDegenerate )
	{
		row[1] /= scale.y;
	}

	// Remove XZ and YZ shear by orthogonalizing the third row against the
	// first two, then compute Z scale and normalize the third row.
	row[2] -= row[0].dot( row[2] ) * row[0];
	row[2] -= row[1].dot( row[2] ) * row[1];
	scale.z = row[2].length();
	const bool zScaleDegenerate = !Imath::checkForZeroScaleInRow( scale.z, row[2], /* exc = */ false );
	if( !zScaleDegenerate )
	{
		row[2] /= scale.z;
	}

	scale *= maxVal;

	// At most one row can be degenerate (zero length) and still leave us
	// enough information to reconstruct a valid orientation - reconstruct it
	// via the cross product of the other two, already-orthonormal, rows. Two
	// or more degenerate rows leave nothing to reconstruct from, so we fall
	// back to an identity orientation.
	const int numDegenerate = int( xScaleDegenerate ) + int( yScaleDegenerate ) + int( zScaleDegenerate );
	if( numDegenerate > 1 )
	{
		orientation = Quatf();
		return;
	}
	else if( numDegenerate == 1 )
	{
		if( xScaleDegenerate )
		{
			row[0] = row[1].cross( row[2] );
		}
		else if( yScaleDegenerate )
		{
			row[1] = row[2].cross( row[0] );
		}
		else
		{
			row[2] = row[0].cross( row[1] );
		}
	}
	// Check for a coordinate system flip. If the determinant is negative,
	// negate the matrix and the scale factors to compensate.
	else if( row[0].dot( row[1].cross( row[2] ) ) < 0.0f )
	{
		row[0] *= -1; row[1] *= -1; row[2] *= -1;
		scale *= -1;
	}

	// The rows are now orthonormal, so form a pure rotation matrix from which
	// we can extract the orientation.
	orientation = extractQuat(
		M44f(
			row[0].x, row[0].y, row[0].z, 0.0f,
			row[1].x, row[1].y, row[1].z, 0.0f,
			row[2].x, row[2].y, row[2].z, 0.0f,
			0.0f, 0.0f, 0.0f, 1.0f
		)
	);
}

IECoreScene::PointInstancerPtr mergePointInstancers( IECoreScene::PointInstancerPtr &&a, IECoreScene::PointInstancerPtr &&b )
{
	size_t combinedNum = a->getNumPoints() + b->getNumPoints();
	PointInstancerPtr result = new PointInstancer( combinedNum );

	StringVectorDataPtr combinedPrototypeRootsData = a->variableData<StringVectorData>(
		"prototypeRoots", PrimitiveVariable::Constant
	);
	auto &combinedPrototypeRoots = combinedPrototypeRootsData->writable();

	for( int &i : b->variableData<IntVectorData>( "prototypeIndex" )->writable() )
	{
		i += combinedPrototypeRoots.size();
	}

	StringVectorDataPtr bPrototypeRootsData = b->variableData<StringVectorData>(
		"prototypeRoots", PrimitiveVariable::Constant
	);
	auto &bPrototypeRoots = bPrototypeRootsData->readable();
	combinedPrototypeRoots.insert( combinedPrototypeRoots.end(), bPrototypeRoots.begin(), bPrototypeRoots.end() );

	result->setPrototypes( combinedPrototypeRootsData );

	vector<size_t> pointOffsets = { 0, a->getNumPoints() };

	fillPrimVars(
		nullptr,
		2,
		[&]( size_t i ) -> std::pair< const PrimitiveVariableMap*, size_t >
		{
			return {
				i ? &b->variables : &a->variables,
				i ? b->getNumPoints() : a->getNumPoints()
			};
		},
		pointOffsets, combinedNum, result->variables
	);

	return result;
}

} // namespace

std::map<IECore::MurmurHash,IECoreScene::PointInstancerPtr> Private::PointInstancerAlgo::flatten( const IECoreScene::PointInstancer *instancer, const RendererAlgo::RenderOptions &renderOptions, const ScenePlug *scene )
{
	// \todo - kinda feels like this might be clearer if it was an argument?
	const auto &currentPath = Context::current()->get<ScenePlug::ScenePath>( ScenePlug::scenePathContextName );

	FlatteningInfo flatteningInfo = getFlatteningInfo( instancer, renderOptions, scene, currentPath );

	if( !flatteningInfo.size() )
	{
		return {};
	}

	std::map< IECore::MurmurHash, PointInstancerPtr > results;

	for( auto &[ key, flatteningPtr ] : flatteningInfo )
	{
		const FlatteningInfoChunk &flattening = *flatteningPtr;
		if( !flattening.numFlattenedPoints )
		{
			continue;
		}

		PointInstancerPtr result = new PointInstancer( flattening.numFlattenedPoints );

		// \todo : Converting these ScenePaths to strings is pointless waste - these flattened
		// PointInstancers cannot be interpreted as regular PointInstancers ( this would result in
		// doubled up transforms ), they must be passed to PointInstancerAlgo::prototypes().
		// prototypes() requires ScenePaths not strings - converting to strings and then back to
		// ScenePaths is just a waste of time, but we're keeping it for now to avoid changing the
		// API.
		IECore::StringVectorDataPtr stringFlattenedPrototypesData = new IECore::StringVectorData();
		auto &stringFlattenedPrototypes = stringFlattenedPrototypesData->writable();
		stringFlattenedPrototypes.reserve( flattening.flattenedPrototypeRoots.size() );

		for( const ScenePlug::ScenePath &p : flattening.flattenedPrototypeRoots )
		{
			stringFlattenedPrototypes.push_back( ScenePlug::pathToString( p ) );
		}

		result->setPrototypes( stringFlattenedPrototypesData );

		IntVectorDataPtr flattenedPrototypeIndicesData = new IntVectorData;
		result->setPrototypeIndex( flattenedPrototypeIndicesData );
		auto &flattenedPrototypeIndices = flattenedPrototypeIndicesData->writable();
		flattenedPrototypeIndices.resize( flattening.numFlattenedPoints );

		V3fVectorDataPtr flattenedPositionData = new V3fVectorData;
		result->setPosition( flattenedPositionData );
		auto &flattenedPosition = flattenedPositionData->writable();
		flattenedPosition.resize( flattening.numFlattenedPoints );

		V3fVectorDataPtr flattenedScaleData = new V3fVectorData;
		result->setScale( flattenedScaleData );
		auto &flattenedScale = flattenedScaleData->writable();
		flattenedScale.resize( flattening.numFlattenedPoints );

		QuatfVectorDataPtr flattenedOrientationData = new QuatfVectorData;
		result->setOrientation( flattenedOrientationData );
		auto &flattenedOrientation = flattenedOrientationData->writable();
		flattenedOrientation.resize( flattening.numFlattenedPoints );

		Int64VectorDataPtr flattenedIDData;
		vector<int64_t> *flattenedID = nullptr;
		auto id = instancer->getID();
		if( id )
		{
			flattenedIDData = new Int64VectorData();
			result->setID( flattenedIDData );
			flattenedID = &flattenedIDData->writable();
			flattenedID->resize( flattening.numFlattenedPoints );
		}

		// Fill the standard vertex data, parallelising across points.

		PointInstancer::TransformQuery transformQuery( *instancer );

		auto prototypeIndex = instancer->getPrototypeIndex();

		tbb::task_group_context taskGroupContext( tbb::task_group_context::isolated );

		tbb::parallel_for(

			tbb::blocked_range<size_t>( 0, prototypeIndex.size() ),

			[&]( const tbb::blocked_range<size_t> &r )
			{

				for( size_t pointIndex = r.begin(); pointIndex < r.end(); ++pointIndex )
				{
					if( flattening.pointOffsets[pointIndex] == g_hiddenPointOffset )
					{
						continue;
					}

					size_t flattenedPointIndex = flattening.pointOffsets[pointIndex];
					for( const auto &location : flattening.flattenedPrototypes[prototypeIndex[pointIndex]]->locations )
					{
						flattenedPrototypeIndices[flattenedPointIndex] = location.index;

						M44f m = location.transform * transformQuery.transform( pointIndex );
						flattenedPosition[flattenedPointIndex] = m.translation();

						extractScaleAndOrientation( m, flattenedScale[flattenedPointIndex], flattenedOrientation[flattenedPointIndex] );

						if( flattenedID )
						{
							(*flattenedID)[flattenedPointIndex] = id[pointIndex];
						}

						flattenedPointIndex++;
					}
				}

			},

			taskGroupContext
		);


		fillPrimVars(
			instancer,
			prototypeIndex.size(),
			[&flattening, &prototypeIndex]( size_t i ) -> std::pair< const PrimitiveVariableMap*, size_t >
			{
				const FlattenedPrototypeChunk* flattenedPrototypeChunk = flattening.flattenedPrototypes[ prototypeIndex[i] ].get();
				return {
					flattenedPrototypeChunk ? &flattenedPrototypeChunk->primVarOverrides : nullptr,
					flattenedPrototypeChunk ? flattenedPrototypeChunk->locations.size() : 0
				};
			},
			flattening.pointOffsets, flattening.numFlattenedPoints, result->variables
		);

		IECore::MurmurHash resultKey = primVarsMatchKey( result->variables );

		auto existingIt = results.find( resultKey );
		if( existingIt != results.end() )
		{
			// Corner case : It's possible for two chunks that are processed using different
			// sets of prim vars to end up having the same prim vars after processing ( ie.
			// if the instanceAttributes() of this instancer are a superset of the
			// instanceAttributes of nested instancers ). In this case, as a final step, we
			// need to merge the point instancers produced by the two chunks.
			results[resultKey] = mergePointInstancers( std::move( existingIt->second ), std::move( result ) );
		}
		else
		{
			results[resultKey] = result;
		}
	}

	return results;
}
