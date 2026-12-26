//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Lucien Fostier. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//     * Redistributions of source code must retain the above copyright
//       notice, this list of conditions and the following disclaimer.
//
//     * Redistributions in binary form must reproduce the above copyright
//       notice, this list of conditions and the following disclaimer in the
//       documentation and/or other materials provided with the distribution.
//
//     * Neither the name of Image Engine Design nor the names of any
//       other contributors to this software may be used to endorse or
//       promote products derived from this software without specific prior
//       written permission.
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
#include "GafferOFX/Host.h"

#include "GafferOFX/EffectImageInstance.h"
#include "GafferOFX/OFXImageNode.h"

#include "IECore/MessageHandler.h"

#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>

#include <fstream>
#include <map>
#include <sys/stat.h>

using namespace GafferOFX;

Host::Host()
{
	_properties.setIntProperty(kOfxPropAPIVersion, 1, 0);
	_properties.setIntProperty(kOfxPropAPIVersion, 4, 1);
	_properties.setStringProperty(kOfxPropName, "GafferOFXHost");
	_properties.setStringProperty(kOfxPropLabel, "Gaffer OFX Host");
	_properties.setIntProperty(kOfxPropVersion, 1, 0);
	_properties.setIntProperty(kOfxPropVersion, 0, 1);
	_properties.setStringProperty(kOfxPropVersionLabel, "1.0");
	_properties.setIntProperty(kOfxImageEffectHostPropIsBackground, 0);
	_properties.setIntProperty(kOfxImageEffectPropSupportsOverlays, 0);
	_properties.setIntProperty(kOfxImageEffectPropSupportsMultiResolution, 1);
	_properties.setIntProperty(kOfxImageEffectPropSupportsTiles, true);
	_properties.setIntProperty(kOfxImageEffectPropTemporalClipAccess, true);
	_properties.setStringProperty(kOfxImageEffectPropSupportedComponents,  kOfxImageComponentRGBA, 0);
	_properties.setStringProperty(kOfxImageEffectPropSupportedComponents,  kOfxImageComponentAlpha, 1);
	_properties.setStringProperty(kOfxImageEffectPropSupportedContexts, kOfxImageEffectContextGenerator, 0 );
	_properties.setStringProperty(kOfxImageEffectPropSupportedContexts, kOfxImageEffectContextFilter, 1);
	_properties.setStringProperty(kOfxImageEffectPropSupportedContexts, kOfxImageEffectContextGeneral, 2 );
	_properties.setStringProperty(kOfxImageEffectPropSupportedContexts, kOfxImageEffectContextTransition, 3 );
	_properties.setStringProperty(kOfxImageEffectPropSupportedPixelDepths, kOfxBitDepthFloat, 0);
	_properties.setIntProperty(kOfxImageEffectPropSupportsMultipleClipDepths, 0);
	_properties.setIntProperty(kOfxImageEffectPropSupportsMultipleClipPARs, 1);
	_properties.setIntProperty(kOfxImageEffectPropSetableFrameRate, 0);
	_properties.setIntProperty(kOfxImageEffectPropSetableFielding, 0);
	_properties.setIntProperty(kOfxParamHostPropSupportsCustomInteract, 0 );
	_properties.setIntProperty(kOfxParamHostPropSupportsStringAnimation, 0 );
	_properties.setIntProperty(kOfxParamHostPropSupportsChoiceAnimation, 0 );
	_properties.setIntProperty(kOfxParamHostPropSupportsBooleanAnimation, 0 );
	_properties.setIntProperty(kOfxParamHostPropSupportsCustomAnimation, 0 );
	_properties.setIntProperty(kOfxParamHostPropMaxParameters, -1);
	_properties.setIntProperty(kOfxParamHostPropMaxPages, 0);
	_properties.setIntProperty(kOfxParamHostPropPageRowColumnCount, 0, 0 );
	_properties.setIntProperty(kOfxParamHostPropPageRowColumnCount, 0, 1 );
}

OFX::Host::ImageEffect::Instance* Host::newInstance(
	void* clientData,
	OFX::Host::ImageEffect::ImageEffectPlugin* plugin,
	OFX::Host::ImageEffect::Descriptor& desc,
	const std::string& context
)
{
	auto instance = new EffectImageInstance(plugin, desc, context);
	instance->setNode(static_cast<OFXImageNode*>(clientData));
	return instance;
}

OFX::Host::ImageEffect::Descriptor *Host::makeDescriptor(
	OFX::Host::ImageEffect::ImageEffectPlugin* plugin
)
{
	// The HostSupport API returns a raw pointer; `PluginCache` takes
	// ownership.
	return new OFX::Host::ImageEffect::Descriptor( plugin );
}

OFX::Host::ImageEffect::Descriptor *Host::makeDescriptor(
	const OFX::Host::ImageEffect::Descriptor &rootContext,
	OFX::Host::ImageEffect::ImageEffectPlugin *plugin
)
{
	return new OFX::Host::ImageEffect::Descriptor( rootContext, plugin );
}

OFX::Host::ImageEffect::Descriptor *Host::makeDescriptor(
	const std::string &bundlePath,
	OFX::Host::ImageEffect::ImageEffectPlugin *plugin
)
{
	return new OFX::Host::ImageEffect::Descriptor( bundlePath, plugin );
}

OfxStatus Host::vmessage(
	const char* type,
	const char* id,
	const char* format,
	va_list args
)
{
	// Format safely without consuming the original `va_list` twice.
	va_list cpy;
	va_copy( cpy, args );
	int n = vsnprintf( nullptr, 0, format, cpy );
	va_end( cpy );

	std::string msg;
	if( n >= 0 )
	{
		msg.resize( n );
		vsnprintf( msg.data(), n + 1, format, args );
	}
	else
	{
		msg = format;
	}

	std::string ctx = "GafferOFX::Host";
	if( id && id[0] )
	{
		ctx += " [";
		ctx += id;
		ctx += "]";
	}

	IECore::MessageHandler::Level level = IECore::MessageHandler::Info;
	if( type )
	{
		if( strcmp( type, kOfxMessageFatal ) == 0 || strcmp( type, kOfxMessageError ) == 0 )
		{
			level = IECore::MessageHandler::Error;
		}
		else if( strcmp( type, kOfxMessageWarning ) == 0 )
		{
			level = IECore::MessageHandler::Warning;
		}
		else if( strcmp( type, kOfxMessageLog ) == 0 )
		{
			level = IECore::MessageHandler::Debug;
		}
	}

	IECore::msg( level, ctx, msg );

	const bool isQuestion = type && strcmp( type, kOfxMessageQuestion ) == 0;
	if( isQuestion )
	{
		// There is no UI prompt, so we default to Yes and do not block renders.
		return kOfxStatReplyYes;
	}
	return kOfxStatOK;
}

OfxStatus Host::setPersistentMessage(const char* type,
								const char* id,
								const char* format,
								va_list args)
{
	// Format once, store for UI polling, and log through `MessageHandler`.
	std::string msg;
	va_list cpy;
	va_copy( cpy, args );
	int n = vsnprintf( nullptr, 0, format, cpy );
	va_end( cpy );
	if( n >= 0 )
	{
		msg.resize( n );
		va_list cpy2;
		va_copy( cpy2, args );
		vsnprintf( msg.data(), n + 1, format, cpy2 );
		va_end( cpy2 );
	}
	else
	{
		msg = format;
	}
	{
		std::lock_guard<std::mutex> lock( m_persistentMessageMutex );
		m_persistentMessage = msg;
	}
	if( EffectImageInstance *instance = EffectImageInstance::currentInstance() )
	{
		instance->setPersistentMessage( msg );
	}

	std::string ctx = "GafferOFX::Host";
	if( id && id[0] )
	{
		ctx += " [";
		ctx += id;
		ctx += "]";
	}
	IECore::MessageHandler::Level level = IECore::MessageHandler::Info;
	if( type )
	{
		if( strcmp( type, kOfxMessageFatal ) == 0 || strcmp( type, kOfxMessageError ) == 0 )
		{
			level = IECore::MessageHandler::Error;
		}
		else if( strcmp( type, kOfxMessageWarning ) == 0 )
		{
			level = IECore::MessageHandler::Warning;
		}
		else if( strcmp( type, kOfxMessageLog ) == 0 )
		{
			level = IECore::MessageHandler::Debug;
		}
	}
	IECore::msg( level, ctx, msg );

	if( type && strcmp( type, kOfxMessageQuestion ) == 0 )
	{
		return kOfxStatReplyYes;
	}
	return kOfxStatOK;
}

OfxStatus Host::clearPersistentMessage()
{
	{
		std::lock_guard<std::mutex> lock( m_persistentMessageMutex );
		m_persistentMessage.clear();
	}
	if( EffectImageInstance *instance = EffectImageInstance::currentInstance() )
	{
		instance->setPersistentMessage( "" );
	}
	return kOfxStatOK;
}

Host& Host::instance()
{
	static Host instance;
	return instance;
}

std::vector<std::string> Host::pluginIDs()
{
	std::vector<std::string> result;
	for( const auto &[id, plugin] : m_pluginCache.getPluginsByID() )
	{
		result.push_back( id );
	}
	return result;
}

std::map<std::string, std::string> Host::pluginBundles()
{
	std::map<std::string, std::string> result;
	for( const auto &[id, plugin] : m_pluginCache.getPluginsByID() )
	{
		std::string bundlePath = plugin->getBinary()->getBundlePath();
		// Extract the bundle name from a path such as
		// `"/path/to/Plugin.ofx.bundle"`.
		size_t slash = bundlePath.rfind( '/' );
		std::string bundleName = ( slash != std::string::npos ) ? bundlePath.substr( slash + 1 ) : bundlePath;
		// Strip the `.bundle` suffix.
		{
			size_t dot = bundleName.rfind( ".bundle" );
			if( dot != std::string::npos )
			{
				bundleName = bundleName.substr( 0, dot );
			}
		}
		// Strip the `.ofx` suffix if present, as in `"Plugin.ofx.bundle"`.
		{
			size_t dot = bundleName.rfind( ".ofx" );
			if( dot != std::string::npos )
			{
				bundleName = bundleName.substr( 0, dot );
			}
		}
		result[id] = bundleName;
	}
	return result;
}

void Host::findOFXPlugins()
{
	// Rescan from empty. The global cache does not deduplicate, so
	// re-reading the XML and rescanning would append a second copy of
	// every plugin and rewrite them all to disk, doubling the file on
	// each call. Callers must not hold live effect instances across a
	// rescan, because clearing unloads plugin binaries.
	OFX::Host::PluginCache::clearPluginCache();
	OFX::Host::PluginCache::getPluginCache()->setCacheVersion("GafferOFXCache");

	m_pluginCache = OFX::Host::ImageEffect::PluginCache(Host::instance());
	m_pluginCache.registerInCache(*OFX::Host::PluginCache::getPluginCache());

	// We use `$HOME/gaffer`, Gaffer's user home directory, where user
	// scripts, startup files and preferences live, for the plugin cache.
	std::string cachePath;
	const char *home = getenv("HOME");
	if( home )
	{
		cachePath = std::string( home ) + "/gaffer";
		if( mkdir( cachePath.c_str(), 0755 ) != 0 && errno != EEXIST )
		{
			// If there is nowhere to cache, scan without persisting.
			cachePath.clear();
		}
		else
		{
			cachePath += "/GafferOFXPluginCache.xml";

			std::ifstream ifs( cachePath );
			OFX::Host::PluginCache::getPluginCache()->readCache( ifs );
			ifs.close();
		}
	}

	OFX::Host::PluginCache::getPluginCache()->scanPluginFiles();

	if( !cachePath.empty() )
	{
		// Write atomically. Concurrent farm tasks share this file, and a
		// truncating write races with their reads. We rename only a
		// complete write, so a filled disk cannot replace a valid cache.
		const std::string tmpPath = cachePath + "." + std::to_string( (long long)getpid() ) + ".tmp";
		bool cacheWritten = false;
		{
			std::ofstream of( tmpPath );
			if( of )
			{
				OFX::Host::PluginCache::getPluginCache()->writePluginCache( of );
				of.close();
				cacheWritten = of.good();
			}
		}
		if( !cacheWritten || std::rename( tmpPath.c_str(), cachePath.c_str() ) != 0 )
		{
			std::remove( tmpPath.c_str() );
		}
	}
}

OFX::Host::ImageEffect::PluginCache GafferOFX::Host::m_pluginCache(instance());
