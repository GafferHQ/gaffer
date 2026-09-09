//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Image Engine Design Inc. All rights reserved.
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

#include "GafferScene/PrimitiveVariablePaint.h"

#include "IECoreScene/Primitive.h"

#include "IECore/DataAlgo.h"
#include "IECore/NullObject.h"

#include "IECore/TypeTraits.h"
#include <unordered_set>

using namespace IECore;
using namespace IECoreScene;
using namespace Gaffer;
using namespace GafferScene;

namespace {

IndexedIO::EntryID g_valueDataName( "valueData" );
IndexedIO::EntryID g_opacityDataName( "opacityData" );
IndexedIO::EntryID g_indicesDataName( "indicesData" );

template< typename T >
constexpr bool isSupportedVectorData()
{
	if constexpr( TypeTraits::IsVectorTypedData< T >::value )
	{
		if constexpr( std::is_same_v< typename T::BaseType, float > )
		{
			using ValueType = typename T::ValueType::value_type;

			// Avoid some types that don't support the same interfaces for blending and initializing
			// to zero. ( If anyone actually needs to paint quaternions or boxes, we could add special
			// case code to handle this correctly ).
			if constexpr( !TypeTraits::IsBox<ValueType>::value && !TypeTraits::IsQuat<ValueType>::value )
			{
				return true;
			}
		}
	}

	return false;
}

} // namespace

GAFFER_NODE_DEFINE_TYPE( PrimitiveVariablePaint );

PrimitiveVariablePaint::Operation::Operation(
	IECore::DataPtr valueData,
	IECore::FloatVectorDataPtr opacityData,
	IECore::IntVectorDataPtr indicesData
)
	: valueData( valueData ), opacityData( opacityData ), indicesData( indicesData )
{
}

PrimitiveVariablePaint::Operation::~Operation()
{
}

bool PrimitiveVariablePaint::Operation::isEqualTo( const IECore::Object *other ) const
{
	if( !Object::isEqualTo( other ) )
	{
		return false;
	}

	const Operation *operation = static_cast<const Operation *>( other );
	if( valueData || operation->valueData )
	{
		if( !( valueData && operation->valueData && valueData->isEqualTo( operation->valueData.get() ) ) )
		{
			return false;
		}
	}

	if( opacityData || operation->opacityData )
	{
		if( !( opacityData && operation->opacityData && opacityData->isEqualTo( operation->opacityData.get() ) ) )
		{
			return false;
		}
	}

	if( indicesData || operation->indicesData )
	{
		if( !( indicesData && operation->indicesData && indicesData->isEqualTo( operation->indicesData.get() ) ) )
		{
			return false;
		}
	}

	return true;
}

void PrimitiveVariablePaint::Operation::hash( IECore::MurmurHash &h ) const
{
	Object::hash( h );
	if( valueData )
	{
		valueData->hash( h );
	}

	if( opacityData )
	{
		opacityData->hash( h );
	}

	if( indicesData )
	{
		indicesData->hash( h );
	}
}

void PrimitiveVariablePaint::Operation::copyFrom( const IECore::Object *other, IECore::Object::CopyContext *context )
{
	Object::copyFrom( other, context );

	const Operation *operation = static_cast<const Operation *>( other );
	valueData = operation->valueData ? context->copy( operation->valueData.get() ) : nullptr;
	opacityData = operation->opacityData ? context->copy( operation->opacityData.get() ) : nullptr;
	indicesData = operation->indicesData ? context->copy( operation->indicesData.get() ) : nullptr;
}

void PrimitiveVariablePaint::Operation::save( IECore::Object::SaveContext *context ) const
{
	Object::save( context );

	IndexedIOPtr container = context->container( staticTypeName(), 1 );
	if( valueData )
	{
		context->save( valueData.get(), container.get(), g_valueDataName );
	}
	if( opacityData )
	{
		context->save( opacityData.get(), container.get(), g_opacityDataName );
	}
	if( indicesData )
	{
		context->save( indicesData.get(), container.get(), g_indicesDataName );
	}
}

void PrimitiveVariablePaint::Operation::load( IECore::Object::LoadContextPtr context )
{
	Object::load( context );

	unsigned int version = 1;
	ConstIndexedIOPtr container = context->container( staticTypeName(), version );

	if( container->hasEntry( g_valueDataName ) )
	{
		valueData = context->load<Data>( container.get(), g_valueDataName );
	}
	if( container->hasEntry( g_opacityDataName ) )
	{
		opacityData = context->load<FloatVectorData>( container.get(), g_opacityDataName );
	}
	if( container->hasEntry( g_indicesDataName ) )
	{
		indicesData = context->load<IntVectorData>( container.get(), g_indicesDataName );
	}
}

void PrimitiveVariablePaint::Operation::memoryUsage( IECore::Object::MemoryAccumulator &accumulator ) const
{
	Object::memoryUsage( accumulator );
	if( valueData )
	{
		accumulator.accumulate( valueData.get() );
	}
	if( opacityData )
	{
		accumulator.accumulate( opacityData.get() );
	}
	if( indicesData )
	{
		accumulator.accumulate( indicesData.get() );
	}
}

void PrimitiveVariablePaint::Operation::apply( IECore::DataPtr &resultData, size_t outputSize ) const
{
	IECore::DataAlgo::dispatch( valueData.get(),
		[outputSize, &resultData, this]( auto *typedValueData )
		{
			using SourceType = typename std::remove_const_t< std::remove_pointer_t<decltype( typedValueData )> >;

			if constexpr( isSupportedVectorData<SourceType>() )
			{
				using ValueType = typename SourceType::ValueType::value_type;

				typename SourceType::Ptr typedResultData = IECore::runTimeCast<SourceType>( resultData );
				if( !typedResultData )
				{
					if( !resultData )
					{
						// If the result hasn't been filled with data yet, start from a vector of
						// zeros
						typedResultData = new SourceType();

						// We're currently expecting this to be used on colors and floats where this will
						// do nothing, but in theory, we could run on types that have interpretations.
						IECore::DataAlgo::setGeometricInterpretation(
							typedResultData.get(),
							IECore::DataAlgo::getGeometricInterpretation( typedValueData )
						);

						typedResultData->writable().resize( outputSize, ValueType( 0.0f ) );
						resultData = typedResultData;
					}
					else
					{
						throw IECore::Exception(
							fmt::format(
								"Cannot apply Operation with value type {} to variable of type {}",
								typedValueData->typeName(), resultData->typeName()
							)
						);
					}
				}

				auto &resultVec = typedResultData->writable();
				auto &typedValue = typedValueData->readable();

				if( indicesData )
				{
					const std::vector<int> &indices = indicesData->readable();

					if( typedValue.size() != indices.size() )
					{
						throw IECore::Exception(
							fmt::format( "Value size {} does not match indices size {}", typedValue.size(), indices.size() )
						);
					}

					if( opacityData )
					{
						const std::vector<float> &opacity = opacityData->readable();

						if( opacity.size() != indices.size() )
						{
							throw IECore::Exception(
								fmt::format( "Opacity size {} does not match indices size {}", opacity.size(), indices.size() )
							);
						}

						for( size_t i = 0; i < indices.size(); i++ )
						{
							if( (size_t)indices[i] >= resultVec.size() )
							{
								throw IECore::Exception(
									fmt::format( "Invalid index {} in variable size {}", indices[i], outputSize )
								);
							}
							resultVec[ indices[i] ] = ( 1 - opacity[i] ) * resultVec[ indices[i] ] + typedValue[i];
						}
					}
					else
					{
						for( size_t i = 0; i < indices.size(); i++ )
						{
							if( (size_t)indices[i] >= resultVec.size() )
							{
								throw IECore::Exception(
									fmt::format( "Invalid index {} in variable size {}", indices[i], outputSize )
								);
							}
							resultVec[ indices[i] ] = typedValue[i];
						}
					}

				}
				else
				{
					// \todo - should we support some sort of reprojection for loading out of date paint? This
					// would require storing a reference P in the paint file
					if( typedValue.size() != outputSize )
					{
						throw IECore::Exception(
							fmt::format( "Value size {} does not match {}", typedValue.size(), outputSize )
						);
					}

					if( opacityData )
					{
						const std::vector<float> &opacity = opacityData->readable();

						if( opacity.size() != outputSize )
						{
							throw IECore::Exception(
								fmt::format( "Opacity size {} does not match {}", opacity.size(), outputSize )
							);
						}

						for( size_t i = 0; i < resultVec.size(); i++ )
						{
							resultVec[i] = ( 1 - opacity[i] ) * resultVec[i] + typedValue[i];
						}
					}
					else
					{
						resultVec = typedValue;
					}
				}

				return;
			}

			throw IECore::Exception( fmt::format(
				"Cannot apply type \"{}\"", typedValueData->typeName()
			) );
		}
	);

}

IE_CORE_DEFINEOBJECTTYPEDESCRIPTION( PrimitiveVariablePaint::Operation );

size_t PrimitiveVariablePaint::g_firstPlugIndex = 0;

PrimitiveVariablePaint::PrimitiveVariablePaint( const std::string &name )
	:	Deformer( name )
{
	storeIndexOfNextChild( g_firstPlugIndex );

	addChild( new Plug( "primitiveVariables", Plug::In ) );
}

PrimitiveVariablePaint::~PrimitiveVariablePaint()
{
}

Gaffer::Plug *PrimitiveVariablePaint::primitiveVariablesPlug()
{
	return getChild<Gaffer::Plug>( g_firstPlugIndex + 0 );
}

const Gaffer::Plug *PrimitiveVariablePaint::primitiveVariablesPlug() const
{
	return getChild<Gaffer::Plug>( g_firstPlugIndex + 0 );
}

bool PrimitiveVariablePaint::affectsProcessedObject( const Gaffer::Plug *input ) const
{
	return
		Deformer::affectsProcessedObject( input ) ||
		primitiveVariablesPlug()->isAncestorOf( input )
	;
}

void PrimitiveVariablePaint::hashProcessedObject( const ScenePath &path, const Gaffer::Context *context, IECore::MurmurHash &h ) const
{
	Deformer::hashProcessedObject( path, context, h );

	for( const auto &primVarPlug : NameValuePlug::Range( *primitiveVariablesPlug() ) )
	{
		if( auto enabledPlug = primVarPlug->enabledPlug() )
		{
			if( !enabledPlug->getValue() )
			{
				continue;
			}
		}

		primVarPlug->namePlug()->hash( h );
		primVarPlug->valuePlug<Gaffer::ObjectPlug>()->hash( h );
	}
}

IECore::ConstObjectPtr PrimitiveVariablePaint::computeProcessedObject( const ScenePath &path, const Gaffer::Context *context, const IECore::Object *inputObject ) const
{
	const Primitive *inputPrimitive = runTimeCast<const Primitive>( inputObject );
	if( !inputPrimitive )
	{
		return inputObject;
	}

	if( !inputPrimitive->arePrimitiveVariablesValid() )
	{
		throw IECore::Exception( "Cannot paint primitive with invalid primitive variables" );
	}

	PrimitivePtr result;
	for( const auto &primVarPlug : NameValuePlug::Range( *primitiveVariablesPlug() ) )
	{
		if( auto enabledPlug = primVarPlug->enabledPlug() )
		{
			if( !enabledPlug->getValue() )
			{
				continue;
			}
		}

		IECore::ConstObjectPtr value = primVarPlug->valuePlug<Gaffer::ObjectPlug>()->getValue();
		if( value->typeId() == NullObjectTypeId )
		{
			continue;
		}

		const Operation *typedValue = IECore::runTimeCast<const Operation>( value.get() );
		if( !typedValue )
		{
			throw IECore::Exception( fmt::format( "Paint value must be of type Operation, not {}.", value->typeName() ) );
		}

		std::string varName = primVarPlug->namePlug()->getValue();

		// TODO : Should we support interpolations other than Vertex? Should it be a plug on PrimitiveVariablePaint?
		// Or stored inside Operation?
		PrimitiveVariable::Interpolation interp = PrimitiveVariable::Vertex;

		size_t variableSize = inputPrimitive->variableSize( interp );
		if( !result )
		{
			result = inputPrimitive->copy();
		}

		auto existingVar = result->variables.find( varName );
		if( existingVar != result->variables.end() && existingVar->second.interpolation != interp )
		{
			IECore::msg( IECore::Msg::Warning, "PrimitiveVariablePaint", fmt::format( "Interpolation mismatch for variable {} at location {}, overwriting instead of compositing.", varName, ScenePlug::pathToString( path ) ) );
			existingVar = result->variables.end();

		}

		DataPtr resultData;

		if( existingVar != result->variables.end() )
		{
			resultData = existingVar->second.expandedData();
		}

		try
		{
			typedValue->apply( resultData, variableSize );
		}
		catch( IECore::Exception &e )
		{
			throw IECore::Exception( fmt::format(
				"Invalid paint for variable {} at location {} : {}",
				varName,
				ScenePlug::pathToString( path ),
				e.what()
			) );
		}

		result->variables[varName] = PrimitiveVariable( interp, resultData );
	}

	if( !result )
	{
		return inputPrimitive;
	}

	return result;
}

bool PrimitiveVariablePaint::adjustBounds() const
{
	if( !Deformer::adjustBounds() )
	{
		return false;
	}

	for( NameValuePlug::Iterator it( primitiveVariablesPlug() ); !it.done(); ++it )
	{
		if( (*it)->namePlug()->getValue() == "P" )
		{
			return true;
		}
	}

	return false;
}
