//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Lucien Fostier. All rights reserved.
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

#include "GafferBindings/DependencyNodeBinding.h"

#include "GafferOFX/Host.h"
#include "GafferOFX/OFXImageNode.h"

#include "IECorePython/ScopedGILRelease.h"

#include <string>
#include <utility>

using namespace boost::python;
using namespace GafferBindings;
using namespace GafferOFX;

namespace
{

boost::python::list pluginIDsWrapper()
{
	boost::python::list result;
	for( const auto &id : Host::pluginIDs() )
	{
		result.append( id );
	}
	return result;
}

boost::python::dict pluginBundlesWrapper()
{
	boost::python::dict result;
	for( const auto &[id, bundle] : Host::pluginBundles() )
	{
		result[id] = bundle;
	}
	return result;
}

bool createPluginInstanceWrapper( OFXImageNode& node )
{
	IECorePython::ScopedGILRelease gilRelease;
	return node.createPluginInstance();

}

bool loadPluginWrapper( OFXImageNode& node, const std::string &pluginId, bool keepExistingValues )
{
	IECorePython::ScopedGILRelease gilRelease;
	return node.loadPlugin( pluginId, keepExistingValues );
}

OfxStatus callVMessage( const char *type, const char *id, const char *fmt, ... )
{
	va_list args;
	va_start( args, fmt );
	OfxStatus s = Host::instance().vmessage( type, id, fmt, args );
	va_end( args );
	return s;
}

OfxStatus callPersistentMessage( const char *type, const char *id, const char *fmt, ... )
{
	va_list args;
	va_start( args, fmt );
	OfxStatus s = Host::instance().setPersistentMessage( type, id, fmt, args );
	va_end( args );
	return s;
}

OfxStatus hostMessageWrapper( const std::string &type, const std::string &id, const std::string &message )
{
	return callVMessage( type.c_str(), id.c_str(), "%s", message.c_str() );
}

OfxStatus hostMessageFormattedWrapper( const std::string &type, const std::string &id, const std::string &fmt, const boost::python::object &arg )
{
	// Test-only `va_list` plumbing check: exactly one plain `%s` conversion
	// is permitted, because anything else would read missing or mistyped
	// arguments.
	int conversions = 0;
	for( size_t i = 0; i < fmt.size(); ++i )
	{
		if( fmt[i] != '%' )
		{
			continue;
		}
		if( i + 1 < fmt.size() && fmt[i + 1] == '%' )
		{
			++i;
			continue;
		}
		++conversions;
		if( conversions > 1 || i + 1 >= fmt.size() || fmt[i + 1] != 's' )
		{
			throw IECore::Exception( "messageFormatted supports a single %s conversion only" );
		}
	}
	if( conversions != 1 )
	{
		throw IECore::Exception( "messageFormatted supports a single %s conversion only" );
	}
	std::string m = boost::python::extract<std::string>( boost::python::str( arg ) );
	return callVMessage( type.c_str(), id.c_str(), fmt.c_str(), m.c_str() );
}

OfxStatus hostPersistentMessageWrapper( const std::string &type, const std::string &id, const std::string &message )
{
	return callPersistentMessage( type.c_str(), id.c_str(), "%s", message.c_str() );
}

OfxStatus hostClearPersistentMessageWrapper()
{
	return Host::instance().clearPersistentMessage();
}

std::string hostPersistentMessageGetter()
{
	return Host::instance().persistentMessage();
}

std::pair<double, double> effectInstanceProjectSizeWrapper( OFXImageNode& node )
{
	if( !createPluginInstanceWrapper( node ) )
	{
		throw IECore::Exception( "Failed to create OFX plugin instance" );
	}
	double xsize, ysize;
	node.effectInstance()->getProjectSize(xsize, ysize);
	return std::make_pair(xsize, ysize);
}

struct PairToTuple
{
	static PyObject* convert( const std::pair<double, double>& p )
	{
		return incref( make_tuple( p.first, p.second ).ptr() );
	}
};

} // namespace

BOOST_PYTHON_MODULE( _GafferOFX )
{
	to_python_converter<std::pair<double, double>, PairToTuple>();

	class_<Host, boost::noncopyable>( "Host", no_init )
		.def("findOFXPlugins", &Host::findOFXPlugins)
		.staticmethod("findOFXPlugins")
		.def("pluginIDs", &pluginIDsWrapper)
		.staticmethod("pluginIDs")
		.def("pluginBundles", &pluginBundlesWrapper)
		.staticmethod("pluginBundles")
		.def("message", &hostMessageWrapper)
		.staticmethod("message")
		.def("_messageFormatted", &hostMessageFormattedWrapper)
		.staticmethod("_messageFormatted")
		.def("setPersistentMessage", &hostPersistentMessageWrapper)
		.staticmethod("setPersistentMessage")
		.def("clearPersistentMessage", &hostClearPersistentMessageWrapper)
		.staticmethod("clearPersistentMessage")
		.def("persistentMessage", &hostPersistentMessageGetter)
		.staticmethod("persistentMessage")
	;

	DependencyNodeClass<OFXImageNode>()
		.def( "createPluginInstance", &createPluginInstanceWrapper )
		.def( "loadPlugin", &loadPluginWrapper, ( arg( "pluginId" ), arg( "keepExistingValues" ) = true ) )
		.def( "effectInstanceProjectSize", &effectInstanceProjectSizeWrapper )
		.def( "rendering", &OFXImageNode::rendering )
		.def( "persistentMessage", &OFXImageNode::persistentMessage )
	;
}
