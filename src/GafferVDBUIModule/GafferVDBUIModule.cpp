//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2015 John Haddon. All rights reserved.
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

#include "boost/python.hpp"

#include "Gaffer/TypedObjectPlug.h"
#include "Gaffer/Private/IECorePreview/LRUCache.h"

#include "IECoreVDB/VDBObject.h"

#include "IECorePython/ScopedGILRelease.h"

#include "IECore/MurmurHash.h"
#include "IECore/SimpleTypedData.h"

#include "openvdb/tools/Count.h"

using namespace std;
using namespace boost::python;
using namespace IECore;
using namespace IECoreVDB;
using namespace Gaffer;

namespace
{

template<typename T>
DataPtr dataFromVDB( T value )
{
	return new TypedData<T>( value );
}

template<typename T>
DataPtr dataFromVDB( const openvdb::math::Vec3<T> &value )
{
	using ImathType = Imath::Vec3<T>;
	return new GeometricTypedData<ImathType>(
		ImathType( value.x(), value.y(), value.z() )
	);
}

DataPtr dataFromVDB( const openvdb::math::half &value )
{
	return new HalfData( (float)value );
}

openvdb::GridBase::ConstPtr grid( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	ConstVDBObjectPtr vdbObject = runTimeCast<const VDBObject>( objectPlug.getValue() );
	VDBObject::ConstFieldPtr field = vdbObject ? vdbObject->readableField( fieldName ) : nullptr;
	return field ? field->grid() : nullptr;
}

StringDataPtr fieldValueType( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	openvdb::GridBase::ConstPtr g = grid( objectPlug, fieldName );
	return g ? new StringData( g->valueType() ) : nullptr;
}

StringVectorDataPtr fieldMetadataNames( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	StringVectorDataPtr result = new StringVectorData;
	if( openvdb::GridBase::ConstPtr g = grid( objectPlug, fieldName ) )
	{
		for( auto it = g->beginMeta(); it != g->endMeta(); ++it )
		{
			result->writable().push_back( it->first );
		}
	}
	return result;
}

DataPtr fieldMetadata( const ObjectPlug &objectPlug, const std::string &fieldName, const std::string &metadataName )
{
	IECorePython::ScopedGILRelease gilRelease;
	if( openvdb::GridBase::ConstPtr g = grid( objectPlug, fieldName ) )
	{
		openvdb::Metadata::ConstPtr m = (*g)[metadataName];
		if( !m )
		{
			return nullptr;
		}

		const std::string typeName = m->typeName();

		if( typeName == openvdb::StringMetadata::staticTypeName() )
		{
			return new StringData( static_cast<const openvdb::StringMetadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::Int64Metadata::staticTypeName() )
		{
			return new Int64Data( static_cast<const openvdb::Int64Metadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::Int32Metadata::staticTypeName() )
		{
			return new IntData( static_cast<const openvdb::Int32Metadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::FloatMetadata::staticTypeName() )
		{
			return new FloatData( static_cast<const openvdb::FloatMetadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::DoubleMetadata::staticTypeName() )
		{
			return new DoubleData( static_cast<const openvdb::DoubleMetadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::BoolMetadata::staticTypeName() )
		{
			return new BoolData( static_cast<const openvdb::BoolMetadata *>( m.get() )->value() );
		}
		else if( typeName == openvdb::Vec3IMetadata::staticTypeName() )
		{
			const openvdb::Vec3i &v = static_cast<const openvdb::Vec3IMetadata *>( m.get() )->value();
			return new V3iData( Imath::V3i( v.x(), v.y(), v.z() ) );
		}
		else
		{
			return new StringData( fmt::format( "Unknown type \"{}\"", typeName ) );
		}
	}
	return nullptr;
}

struct FieldPropertyCacheGetterKey
{

	FieldPropertyCacheGetterKey( const ObjectPlug *objectPlug, const std::string &fieldName )
		:	objectPlug( objectPlug ), fieldName( fieldName )
	{
		hash = objectPlug->hash();
		hash.append( fieldName );
	}

	operator const IECore::MurmurHash &() const
	{
		return hash;
	}

	IECore::MurmurHash hash;
	const ObjectPlug *objectPlug;
	const string fieldName;

};

struct FieldPropertyCache : public IECorePreview::LRUCache<MurmurHash, ConstDataPtr, IECorePreview::LRUCachePolicy::Parallel, FieldPropertyCacheGetterKey>
{

	using PropertyGetter = std::function<ConstDataPtr ( const openvdb::GridBase *grid )>;

	FieldPropertyCache( PropertyGetter propertyGetter )
		:	IECorePreview::LRUCache<MurmurHash, ConstDataPtr, IECorePreview::LRUCachePolicy::Parallel, FieldPropertyCacheGetterKey>(
				[propertyGetter] ( const FieldPropertyCacheGetterKey &key, size_t &cost, const IECore::Canceller *canceller ) -> ConstDataPtr {
					cost = 1;
					if( openvdb::GridBase::ConstPtr g = grid( *key.objectPlug, key.fieldName ) )
					{
						// The OpenVDB function called by our PropertyGetters typically
						// use TBB tasks. Isolate them so they don't go stealing unrelated
						// tasks that could lead to deadlock.
						return tbb::this_task_arena::isolate(
							[&] () {
								return propertyGetter( g.get() );
							}
						);
					}
					return nullptr;
				},
				/* maxCost = */ 1000 // Properties are small but expensive to compute - might as well cache a bunch of them.
			)
	{
	}

};

DataPtr fieldActiveVoxels( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	static FieldPropertyCache g_cache(
		[] ( const openvdb::GridBase *grid ) {
			return new Int64Data( grid->activeVoxelCount() );
		}
	);

	return boost::const_pointer_cast<Data>( g_cache.get( { &objectPlug, fieldName } ) );
}

DataPtr fieldVoxelBound( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	static FieldPropertyCache g_cache(
		[] ( const openvdb::GridBase *grid ) {
			const auto box = grid->evalActiveVoxelBoundingBox();
			return new Box3iData(
				Imath::Box3i(
					Imath::V3i( box.min().x(), box.min().y(), box.min().z() ),
					Imath::V3i( box.max().x(), box.max().y(), box.max().z() )
				)
			);
		}
	);

	return boost::const_pointer_cast<Data>( g_cache.get( { &objectPlug, fieldName } ) );
}

DataPtr fieldMemoryUsage( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	static FieldPropertyCache g_cache(
		[] ( const openvdb::GridBase *grid ) {
			return new UInt64Data( grid->memUsage() );
		}
	);

	return boost::const_pointer_cast<Data>( g_cache.get( { &objectPlug, fieldName } ) );
}

DataPtr fieldMinMaxValue( const ObjectPlug &objectPlug, const std::string &fieldName )
{
	IECorePython::ScopedGILRelease gilRelease;
	static FieldPropertyCache g_cache(

		[] ( const openvdb::GridBase *grid ) {

			CompoundDataPtr result;

			/// \todo Remove when we upgrade to OpenVDB 13.
			using HalfTree = openvdb::tree::Tree4<openvdb::math::half, 5, 4, 3>::Type;
			using HalfGrid = openvdb::Grid<HalfTree>;
			using SupportedGridTypes = openvdb::NumericGridTypes::Append<openvdb::Vec3GridTypes>::Append<HalfGrid>;

			grid->apply<SupportedGridTypes>(

				[&result]( auto &grid ) {

					auto minMax = openvdb::tools::minMax( grid.tree() );

					result = new CompoundData;
					result->writable()["min"] = dataFromVDB( minMax.min() );
					result->writable()["max"] = dataFromVDB( minMax.max() );

				}

			);

			return result;
		}

	);

	return boost::const_pointer_cast<Data>( g_cache.get( { &objectPlug, fieldName } ) );
}

} // namespace

BOOST_PYTHON_MODULE( _GafferVDBUI )
{

	def( "_fieldValueType", &fieldValueType, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldActiveVoxels", &fieldActiveVoxels, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldVoxelBound", &fieldVoxelBound, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldMemoryUsage", &fieldMemoryUsage, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldMinMaxValue", &fieldMinMaxValue, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldMetadataNames", &fieldMetadataNames, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ) ) );
	def( "_fieldMetadata", &fieldMetadata, ( boost::python::arg( "objectPlug" ), boost::python::arg( "fieldName" ), boost::python::arg( "metadataName" ) ) );

}
