//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2016, Image Engine Design Inc. All rights reserved.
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

#include "GafferScene/ShaderTweaks.h"

#include "GafferScene/ClosurePlug.h"
#include "GafferScene/Shader.h"
#include "GafferScene/ShaderTweakProxy.h"

#include "Gaffer/CompoundDataPlug.h"
#include "Gaffer/TweakPlug.h"
#include "Gaffer/ValuePlug.h"

#include "IECoreScene/Shader.h"
#include "IECoreScene/ShaderNetworkAlgo.h"

#include "IECore/SimpleTypedData.h"
#include "IECore/StringAlgo.h"
#include "IECore/TypeTraits.h"
#include "IECore/DataAlgo.h"

#include "boost/algorithm/string/predicate.hpp"

#include "fmt/format.h"

#include <regex>
#include <unordered_map>

using namespace std;
using namespace IECore;
using namespace IECoreScene;
using namespace Gaffer;
using namespace GafferScene;

namespace
{

std::pair<const GafferScene::Shader *, const Gaffer::Plug *> shaderOutput( const Gaffer::TweakPlug *tweakPlug )
{
	const Plug *source = tweakPlug->valuePlug()->source();
	if( source != tweakPlug->valuePlug() )
	{
		if( auto shader = runTimeCast<const GafferScene::Shader>( source->node() ) )
		{
			if( source == shader->outPlug() || shader->outPlug()->isAncestorOf( source ) )
			{
				return { shader, source };
			}
		}
	}
	return { nullptr, nullptr };
}

DataPtr castDataToType( const Data* source, const Data *target )
{
	DataPtr result;
	if( source->typeId() == target->typeId() )
	{
		result = source->copy();
	}

	DataAlgo::dispatch( target,
		[source, &result]( const auto *targetTyped )
		{
			using TargetType = typename std::remove_const_t<std::remove_pointer_t<decltype( targetTyped )> >;
			if constexpr( TypeTraits::IsSimpleTypedData<TargetType>::value )
			{
				using TargetValueType = typename TargetType::ValueType;
				if constexpr( std::is_arithmetic_v< TargetValueType > )
				{
					DataAlgo::dispatch( source,
						[&result]( const auto *sourceTyped )
						{
							using SourceType = typename std::remove_const_t<std::remove_pointer_t<decltype( sourceTyped )> >;
							if constexpr( TypeTraits::IsNumericSimpleTypedData<SourceType>::value )
							{
								result = new TargetType( sourceTyped->readable() );
							}
						}
					);
					return;
				}

				if constexpr( TypeTraits::IsVec3<TargetValueType>::value || TypeTraits::IsColor<TargetValueType>::value )
				{
					DataAlgo::dispatch( source,
						[&result]( const auto *sourceTyped )
						{
							using SourceType = typename std::remove_const_t<std::remove_pointer_t<decltype( sourceTyped )> >;
							if constexpr( TypeTraits::IsSimpleTypedData<SourceType>::value )
							{
								using SourceValueType = typename SourceType::ValueType;
								if constexpr(
									TypeTraits::IsVec3TypedData<SourceValueType>::value ||
									TypeTraits::IsColor<SourceValueType>::value
								)
								{
									typename TargetType::ValueType r;
									r[0] = sourceTyped->readable()[0];
									r[1] = sourceTyped->readable()[1];
									r[2] = sourceTyped->readable()[2];
									result = new TargetType( r );
								}
							}
						}
					);
					return;
				}
			}

		}
	);

	if( !result )
	{
		throw IECore::Exception( fmt::format(
			"Cannot connect auto proxy from \"{}\" tweak to shader input of type \"{}\"",
			source->typeName(), target->typeName()
		) );
	}

	return result;
}

void checkForCycleWalkDownstream( const ShaderNetwork &network, const IECore::InternedString &shader, std::unordered_set<IECore::InternedString> &dependentShaders )
{
	if( dependentShaders.insert( shader ).second )
	{
		for( const auto &connection : network.outputConnections( shader ) )
		{
			checkForCycleWalkDownstream( network, connection.destination.shader, dependentShaders );
		}
	}
}

void checkForCycle( const ShaderNetwork &network, const IECore::InternedString &destShader, std::unordered_set<IECore::InternedString> &dependentShadersCache, const IECore::InternedString &sourceShader )
{
	if( !dependentShadersCache.size() )
	{
		checkForCycleWalkDownstream( network, destShader, dependentShadersCache );
	}

	if( dependentShadersCache.find( sourceShader ) != dependentShadersCache.end() )
	{
		throw IECore::Exception( fmt::format(
			"Cannot use \"{}\" in ShaderTweakProxy when tweaking \"{}\", this would create cycle in shader network.",
			sourceShader.string(), destShader.string()
		) );
	}
}

bool applyTweakInternal( ShaderNetwork *shaderNetwork, unordered_map<InternedString, IECoreScene::ShaderPtr> &modifiedShaders, const TweakPlug *tweakPlug, const ShaderNetwork *inputNetwork, const std::string &tweakLabel, const ShaderNetwork::Parameter &parameter, const std::optional<std::string> &shaderTypeFilter, const IECoreScene::Shader *shader, TweakPlug::MissingMode missingMode, bool &removedConnections )
{
	if( !shader )
	{
		shader = shaderNetwork->getShader( parameter.shader );
	}

	if( !shader )
	{
		if( missingMode != TweakPlug::MissingMode::Ignore )
		{
			throw IECore::Exception( fmt::format(
				"Cannot apply tweak \"{}\" because shader \"{}\" does not exist",
				tweakLabel, parameter.shader.string()
			) );
		}
		else
		{
			return false;
		}
	}

	if( shaderTypeFilter && shader->getName() != *shaderTypeFilter )
	{
		return false;
	}

	const TweakPlug::Mode mode = static_cast<TweakPlug::Mode>( tweakPlug->modePlug()->getValue() );
	const ShaderNetwork::Parameter originalInput = shaderNetwork->input( parameter );

	if( inputNetwork )
	{
		if( originalInput )
		{
			shaderNetwork->removeConnection( { originalInput, parameter } );
			removedConnections = true;
		}

		if( !inputNetwork->getOutput() )
		{
			// Nothing to connect
			return false;
		}

		if( mode == TweakPlug::Mode::Replace )
		{
			if( !shader->parametersData()->member<Data>( parameter.name ) )
			{
				if( missingMode != TweakPlug::MissingMode::Ignore )
				{
					throw IECore::Exception( fmt::format(
						"Cannot apply tweak \"{}\" because shader \"{}\" does not have parameter \"{}\"",
						tweakLabel, parameter.shader.string(), parameter.name.string()
					) );
				}
				else
				{
					return false;
				}
			}
		}
		else if( mode == TweakPlug::Mode::Remove )
		{
			return false;
		}
		else if( mode != TweakPlug::Mode::Create )
		{
			/// \todo Might be nice to support CreateIfMissing too, but does "missing" refer to
			/// the existence of the value or the connection in this case?
			throw IECore::Exception( fmt::format( "Cannot apply tweak \"{}\" to \"{}.{}\" : Mode must be \"Replace\" or \"Create\" when inserting a connection", tweakLabel, parameter.shader.string(), parameter.name.string() ) );
		}

		const auto inputParameter = ShaderNetworkAlgo::addShaders( shaderNetwork, inputNetwork );
		shaderNetwork->addConnection( { inputParameter, parameter } );

		static IECore::InternedString hasProxyNodesIdentifier( "__hasProxyNodes" );

		const BoolData* hasProxyNodes = inputNetwork->blindData()->member<BoolData>( hasProxyNodesIdentifier );
		if( hasProxyNodes && hasProxyNodes->readable() )
		{
			// It would be more efficient to search for and process tweak sources just in
			// `inputNetwork` before merging it to `shaderNetwork` ... but this would require
			// dealing with weird connections where the input node handle is relative to `shaderNetwork`,
			// but the output handle is relative to `inputNetwork`. This can't currently be done if there
			// are nodes in the two networks with the same name, which get uniquified during addShaders.
			// This could be solved with an optional output unordered_map<oldHandle, newHandle>
			// from addShaders(). For the moment, however, Doing this after merging simplifies all that.

			// If we need to check for cycles, we will need to populate a set of dependent shaders.
			// We cache it in case there are multiple proxies connected to the same tweak.
			std::unordered_set<IECore::InternedString> dependentShadersCache;

			for( const auto &i : shaderNetwork->shaders() )
			{
				if( !ShaderTweakProxy::isProxy( i.second.get() ) )
				{
					continue;
				}

				const StringData* targetShaderData =
					i.second->parametersData()->member<StringData>( "targetShader" );
				if( !targetShaderData )
				{
					throw IECore::Exception( "Cannot find target shader parameter on ShaderTweakProxy" );
				}
				const std::string &sourceShader = targetShaderData->readable();

				ShaderNetwork::ConnectionRange range = shaderNetwork->outputConnections( i.first );
				const std::vector<ShaderNetwork::Connection> outputConnections( range.begin(), range.end() );


				for( const auto &c : outputConnections )
				{

					shaderNetwork->removeConnection( c );
					removedConnections = true;

					if( sourceShader == "" )
					{
						if( originalInput )
						{
							shaderNetwork->addConnection( { originalInput, c.destination } );
						}
						else
						{
							const IECoreScene::Shader *proxyConnectedShader = shaderNetwork->getShader( c.destination.shader );
							if( !proxyConnectedShader )
							{
								throw IECore::Exception( fmt::format( "ShaderTweakProxy connected to non-existent shader \"{}\"", c.destination.shader.string() ) );
							}

							// Regular tweak
							IECoreScene::ShaderPtr &modifiedShader = modifiedShaders[c.destination.shader];
							if( !modifiedShader )
							{
								modifiedShader = proxyConnectedShader->copy();
							}

							const IECore::Data *origDestParameter = modifiedShader->parametersData()->member(c.destination.name, /* throwExceptions = */ true );
							modifiedShader->parameters()[c.destination.name] = castDataToType( shader->parametersData()->member( parameter.name, /* throwExceptions = */ true ), origDestParameter );
						}
					}
					else
					{
						checkForCycle( *shaderNetwork, parameter.shader, dependentShadersCache, sourceShader );
						shaderNetwork->addConnection( { { sourceShader, c.source.name }, c.destination } );
					}
				}
			}
		}

		return true;
	}
	else
	{
		// Regular tweak

		if( originalInput )
		{
			if( mode != TweakPlug::Mode::Replace && mode != TweakPlug::Mode::Create && mode != TweakPlug::Mode::Remove )
			{
				throw IECore::Exception( fmt::format(
					"Cannot apply tweak \"{}\" to \"{}.{}\" : \"{}\" mode is not compatible with an existing input connection.",
					tweakLabel, parameter.shader.string(), parameter.name.string(),
					TweakPlug::modeToString( mode )
				) );
			}
			else if( tweakPlug->valuePlug<ClosurePlug>() && mode != TweakPlug::Mode::Remove )
			{
				// ClosurePlug without an input. Leave the original connection alone.
				return false;
			}
			else
			{
				// Remove connection in preparation for tweaking the value.
				shaderNetwork->removeConnection( { originalInput, parameter } );
				removedConnections = true;
			}
		}

		IECoreScene::ShaderPtr &modifiedShader = modifiedShaders[parameter.shader];
		if( !modifiedShader )
		{
			modifiedShader = shader->copy();
		}

		return tweakPlug->applyTweak(
			[&parameter, &modifiedShader]( const std::string &valueName, const bool withFallback )
			{
				return modifiedShader->parametersData()->member( parameter.name );
			},
			[&parameter, &modifiedShader]( const std::string &valueName, DataPtr newData )
			{
				if( newData )
				{
					modifiedShader->parameters()[parameter.name] = newData;
					return true;
				}
				else
				{
					return static_cast<bool>(
						modifiedShader->parameters().erase( parameter.name )
					);
				}
			},
			missingMode
		);
	}
}

IECore::InternedString regexSubMatchToInterned( const std::ssub_match &subMatch )
{
	return IECore::InternedString( &( *subMatch.first ), subMatch.length() );
}

const std::string g_optionPrefix( "option:" );

}  // namespace

GAFFER_NODE_DEFINE_TYPE( ShaderTweaks );

size_t ShaderTweaks::g_firstPlugIndex = 0;

ShaderTweaks::ShaderTweaks( const std::string &name )
	:	AttributeProcessor( name )
{
	storeIndexOfNextChild( g_firstPlugIndex );
	addChild( new StringPlug( "shader" ) );
	addChild( new BoolPlug( "ignoreMissing", Plug::In, false ) );
	addChild( new TweaksPlug( "tweaks" ) );
	addChild( new BoolPlug( "localise", Plug::In, false ) );
}

ShaderTweaks::~ShaderTweaks()
{
}

Gaffer::StringPlug *ShaderTweaks::shaderPlug()
{
	return getChild<Gaffer::StringPlug>( g_firstPlugIndex );
}

const Gaffer::StringPlug *ShaderTweaks::shaderPlug() const
{
	return getChild<Gaffer::StringPlug>( g_firstPlugIndex );
}

Gaffer::BoolPlug *ShaderTweaks::ignoreMissingPlug()
{
	return getChild<Gaffer::BoolPlug>( g_firstPlugIndex + 1 );
}

const Gaffer::BoolPlug *ShaderTweaks::ignoreMissingPlug() const
{
	return getChild<Gaffer::BoolPlug>( g_firstPlugIndex + 1 );
}

Gaffer::TweaksPlug *ShaderTweaks::tweaksPlug()
{
	return getChild<Gaffer::TweaksPlug>( g_firstPlugIndex + 2 );
}

const Gaffer::TweaksPlug *ShaderTweaks::tweaksPlug() const
{
	return getChild<Gaffer::TweaksPlug>( g_firstPlugIndex + 2 );
}

Gaffer::BoolPlug *ShaderTweaks::localisePlug()
{
	return getChild<Gaffer::BoolPlug>( g_firstPlugIndex + 3 );
}

const Gaffer::BoolPlug *ShaderTweaks::localisePlug() const
{
	return getChild<Gaffer::BoolPlug>( g_firstPlugIndex + 3 );
}

bool ShaderTweaks::affectsProcessedAttributes( const Gaffer::Plug *input ) const
{
	return
		AttributeProcessor::affectsProcessedAttributes( input ) ||
		tweaksPlug()->isAncestorOf( input ) ||
		input == shaderPlug() ||
		input == ignoreMissingPlug() ||
		input == localisePlug() ||
		( input == inPlug()->globalsPlug() && !localisePlug()->isSetToDefault() )
	;
}

void ShaderTweaks::hashProcessedAttributes( const Gaffer::Context *context, IECore::MurmurHash &h ) const
{
	if( tweaksPlug()->children().empty() )
	{
		return;
	}

	AttributeProcessor::hashProcessedAttributes( context, h );

	shaderPlug()->hash( h );
	tweaksPlug()->hash( h );
	ignoreMissingPlug()->hash( h );
	localisePlug()->hash( h );

	for( auto &tweak : TweakPlug::Range( *tweaksPlug() ) )
	{
		const auto shaderOutput = ::shaderOutput( tweak.get() );
		if( shaderOutput.first )
		{
			shaderOutput.first->attributesHash( shaderOutput.second, h );
		}
	}

	if( localisePlug()->getValue() )
	{
		if( auto path = context->getIfExists<ScenePlug::ScenePath>( ScenePlug::scenePathContextName ) )
		{
			h.append( inPlug()->fullAttributesHash( *path, /* withGlobalAttributes = */ true ) );
		}
	}
}

IECore::ConstCompoundObjectPtr ShaderTweaks::computeProcessedAttributes( const Gaffer::Context *context, const IECore::CompoundObject *inputAttributes ) const
{
	const string shader = shaderPlug()->getValue();
	if( shader.empty() )
	{
		return inputAttributes;
	}

	const TweaksPlug *tweaksPlug = this->tweaksPlug();
	if( tweaksPlug->children().empty() )
	{
		return inputAttributes;
	}

	const bool ignoreMissing = ignoreMissingPlug()->getValue();

	CompoundObjectPtr result = new CompoundObject;
	result->members() = inputAttributes->members();
	CompoundObject::ObjectMap &out = result->members();

	// We switch our source attributes depending on whether we are
	// localising inherited shaders or just using the ones at the location.

	const CompoundObject::ObjectMap *source = &inputAttributes->members();

	// If we're using fullAttributes, we need to keep them alive.
	ConstCompoundObjectPtr fullAttributes;
	if( localisePlug()->getValue() )
	{
		if( auto path = context->getIfExists<ScenePlug::ScenePath>( ScenePlug::scenePathContextName ) )
		{
			fullAttributes = inPlug()->fullAttributes( *path, /* withGlobalAttributes = */ true );
			source = &fullAttributes->members();
		}
	}

	for( const auto &attribute : *source )
	{
		if( !StringAlgo::matchMultiple( attribute.first, shader ) )
		{
			continue;
		}

		const ShaderNetwork *network = runTimeCast<const ShaderNetwork>( attribute.second.get() );
		if( !network )
		{
			continue;
		}

		ShaderNetworkPtr tweakedNetwork = network->copy();
		if( applyTweaks( tweakedNetwork.get(), ignoreMissing ? TweakPlug::MissingMode::Ignore : TweakPlug::MissingMode::Error ) )
		{
			out[attribute.first] = tweakedNetwork;
		}
	}

	return result;
}

IECore::ConstCompoundObjectPtr ShaderTweaks::computeGlobals( const Gaffer::Context *context, const ScenePlug *parent ) const
{
	// This will have tweaks to `attribute:*` globals applied already.
	ConstCompoundObjectPtr inputGlobals = AttributeProcessor::computeGlobals( context, parent );

	// Now we want to add tweaks to `option:*` globals as well.

	IECore::CompoundObjectPtr result = new CompoundObject;
	IECore::CompoundObjectPtr optionsToProcess = new CompoundObject;

	for( const auto &[name, value] : inputGlobals->members() )
	{
		if( boost::starts_with( name.string(), g_optionPrefix ) )
		{
			optionsToProcess->members()[name.string().substr( g_optionPrefix.size())] = value;
		}
		else
		{
			result->members()[name] = value;
		}
	}

	IECore::ConstCompoundObjectPtr processedOptions = computeProcessedAttributes( context, optionsToProcess.get() );
	for( const auto &[name, value] : processedOptions->members() )
	{
		result->members()[g_optionPrefix+name.string()] = value;
	}

	return result;
}

bool ShaderTweaks::applyTweaks( IECoreScene::ShaderNetwork *shaderNetwork, TweakPlug::MissingMode missingMode ) const
{
	unordered_map<InternedString, IECoreScene::ShaderPtr> modifiedShaders;

	const Plug *tweaksPlug = this->tweaksPlug();

	bool appliedTweaks = false;
	bool removedConnections = false;
	for( const auto &tweakPlug : TweakPlug::Range( *tweaksPlug ) )
	{
		const std::string name = tweakPlug->namePlug()->getValue();
		if( name.empty() )
		{
			continue;
		}

		if( !tweakPlug->enabledPlug()->getValue() )
		{
			continue;
		}

		const auto shaderOutput = ::shaderOutput( tweakPlug.get() );
		ConstCompoundObjectPtr shaderAttributes;
		const ShaderNetwork *inputNetwork = nullptr;
		if( shaderOutput.first )
		{
			// New connection
			shaderAttributes = shaderOutput.first->attributes( shaderOutput.second );
			for( const auto &a : shaderAttributes->members() )
			{
				inputNetwork = runTimeCast<const ShaderNetwork>( a.second.get() );
				if( inputNetwork )
				{
					break;
				}
			}

			if( !inputNetwork )
			{
				// Handle a weird corner case ... if none of the attributes output by Shader::attributes actually
				// contain a shader, then the consistent behaviour is to not assign anything ( same as we would
				// for empty shader networks ). I'm not sure if there's any situation where this branch would actually
				// trigger.
				static ConstShaderNetworkPtr emptyShaderNetwork = new ShaderNetwork();
				inputNetwork = emptyShaderNetwork.get();
			}

		}

		const static std::regex shaderTypeRegex( R"(([^{}]*)(\{shaderType=(.*)\})?\.(.*))" );

		ShaderNetwork::Parameter parameter;
		std::optional<std::string> shaderTypeFilter;

		std::smatch regexMatch;

		// In order to be a valid expression for finding a shader parameter, it should match the regex, and have
		// either a shader handle, or shaderType qualifier
		if( std::regex_match( name, regexMatch, shaderTypeRegex ) && ( regexMatch[1].length() || regexMatch[2].length() ) )
		{
			if( regexMatch[2].length() )
			{
				// Subgroup 3 is just the actual shader type
				shaderTypeFilter = regexSubMatchToInterned( regexMatch[3] );
			}

			if( regexMatch[1].length() )
			{
				parameter.shader = regexSubMatchToInterned( regexMatch[1] );
			}
			else
			{
				// It's allowed to omit the handle when using a shaderType filter,
				// in which case we want to match everything with the shaderType
				parameter.shader = "*";
			}
			parameter.name = regexSubMatchToInterned( regexMatch[4] );
		}
		else
		{
			// If we weren't able to parse it, the name should be a simple parameter name, which we
			// find on the output shader. If there are any special tokens in the name at this point,
			// something has gone wrong.
			const static std::regex hasSyntax( R"([{}.])" );
			if( std::regex_search( name, hasSyntax ) )
			{
				throw IECore::Exception( fmt::format( "Could not parse shader parameter: \"{}\"", name  ) );
			}

			parameter.shader = shaderNetwork->getOutput().shader;
			parameter.name = name;
		}

		if( !IECore::StringAlgo::hasWildcards( parameter.shader.string() ) )
		{
			appliedTweaks |= applyTweakInternal(
				shaderNetwork, modifiedShaders, tweakPlug.get(), inputNetwork,
				name, parameter, shaderTypeFilter, nullptr,
				missingMode, removedConnections
			);
		}
		else
		{
			for( const auto s : shaderNetwork->shaders() )
			{
				if( StringAlgo::match( s.first, parameter.shader ) )
				{
					appliedTweaks |= applyTweakInternal(
						shaderNetwork, modifiedShaders, tweakPlug.get(), inputNetwork,
						name, { s.first, parameter.name }, shaderTypeFilter, s.second.get(),
						TweakPlug::MissingMode::Ignore, removedConnections
					);
				}
			}
		}
	}

	for( auto &x : modifiedShaders )
	{
		shaderNetwork->setShader( x.first, std::move( x.second ) );
	}

	if( removedConnections )
	{
		ShaderNetworkAlgo::removeUnusedShaders( shaderNetwork );
	}

	return appliedTweaks || removedConnections;
}
