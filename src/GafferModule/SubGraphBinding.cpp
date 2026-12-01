//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2013, Image Engine Design Inc. All rights reserved.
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

#include "SubGraphBinding.h"

#include "GafferBindings/DependencyNodeBinding.h"
#include "GafferBindings/SignalBinding.h"

#include "Gaffer/Box.h"
#include "Gaffer/BoxIn.h"
#include "Gaffer/BoxOut.h"
#include "Gaffer/EditScope.h"
#include "Gaffer/Plug.h"
#include "Gaffer/Reference.h"

using namespace boost::python;
using namespace IECorePython;
using namespace Gaffer;
using namespace GafferBindings;

// SubGraph
// ========

namespace GafferBindings
{

// Overrides to prevent the default implementation emitting
// `instanceCreatedSignal()` for wrapped instances. This allows
// us to emit the signal ourselves from our custom metaclass, only
// after the Python subclass is fully constructed.
template<typename T>
inline std::enable_if_t<std::is_base_of_v<SubGraph, T>, void> intrusive_ptr_add_ref( DependencyNodeWrapper<T> *subGraph )
{
	subGraph->addRef();
}

} // namespace GafferBindings

namespace
{

class SubGraphSerialiser : public NodeSerialiser
{

	bool childNeedsSerialisation( const Gaffer::GraphComponent *child, const Serialisation &serialisation ) const override
	{
		if( child->isInstanceOf( Node::staticTypeId() ) )
		{
			const SubGraph *subGraph = static_cast<const SubGraph *>( child->parent() );
			if( !subGraph->isReference() )
			{
				return true;
			}
		}
		return NodeSerialiser::childNeedsSerialisation( child, serialisation );
	}

	bool childNeedsConstruction( const Gaffer::GraphComponent *child, const Serialisation &serialisation ) const override
	{
		const SubGraph *subGraph = static_cast<const SubGraph *>( child->parent() );
		if( child->isInstanceOf( Node::staticTypeId() ) )
		{
			if( !subGraph->isReference() )
			{
				return true;
			}
		}
		else if( auto plug = IECore::runTimeCast<const Plug>( child ) )
		{
			if( subGraph->isReferenceable( plug ) )
			{
				return !subGraph->isReference();
			}
		}
		return NodeSerialiser::childNeedsConstruction( child, serialisation );
	}

	std::string postConstructor( const Gaffer::GraphComponent *graphComponent, const std::string &identifier, Serialisation &serialisation ) const override
	{
		const SubGraph *subGraph = static_cast<const SubGraph *>( graphComponent );

		const std::filesystem::path &fileName = subGraph->referenceFileName();
		if( fileName.empty() )
		{
			return "";
		};

		if( IECore::runTimeCast<const Reference>( subGraph ) )
		{
			// Serialise using deprecated method so we can load again in Gaffer 1.7
			// if needed.
			/// \todo Remove
			return identifier + ".load( \"" + fileName.generic_string() + "\" )\n";
		}
		else
		{
			return identifier + ".loadReference( \"" + fileName.generic_string() + "\" )\n";
		}
	}

};

void loadReferenceWrapper( SubGraph &subGraph, const std::filesystem::path &fileName )
{
	IECorePython::ScopedGILRelease gilRelease;
	subGraph.loadReference( fileName );
}

struct SubGraphSlotCaller
{
	void operator()( boost::python::object slot, SubGraphPtr subGraph )
	{
		try
		{
			slot( subGraph );
		}
		catch( const error_already_set & )
		{
			IECorePython::ExceptionAlgo::translatePythonException();
		}
	}
};

BoxPtr createWrapper( Node *parent, const Set *childNodes )
{
	IECorePython::ScopedGILRelease gilRelease;
	return Box::create( parent, childNodes );
}

/// \todo This is copied from NodeGadgetBinding. Consider consolidating everything
/// into the binding for RefCounted, perhaps by calling a new `RefCounted::postConstructor()`
/// virtual method.
PyObject *subGraphMetaclassCall( PyObject *self, PyObject *args, PyObject *kw )
{
	// Delegate the actual work to the default `type.__call__` method.
	// This will call `__new__` and `__init__` and return a new SubGraph
	// instance.
	PyObject *result = PyType_Type.tp_call( self, args, kw );
	if( result )
	{
		// Emit the `instanceCreatedSignal()`, now that the Python instance
		// has fully constructed.
		auto n = boost::python::extract<SubGraph *>( result )();
		SubGraph::instanceCreatedSignal()( n );
	}
	return result;
}

PyTypeObject *subGraphMetaclass()
{
	static PyTypeObject g_subGraphMetaclass;
	if( !g_subGraphMetaclass.tp_name )
	{
		// Initialise. We derive from the standard Boost Python metaclass
		// because it has functionality critical to making the Boost bindings
		// work. The only thing we're doing is adding `subGraphMetaclassCall`
		// as the implementation of the `__call__` method.
		Py_SET_TYPE( &g_subGraphMetaclass, &PyType_Type );
		g_subGraphMetaclass.tp_name = "Gaffer.SubGraphMetaclass";
		g_subGraphMetaclass.tp_basicsize = PyType_Type.tp_basicsize,
		g_subGraphMetaclass.tp_base = boost::python::objects::class_metatype().get();
		g_subGraphMetaclass.tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE;
		g_subGraphMetaclass.tp_call = subGraphMetaclassCall;
		PyType_Ready( &g_subGraphMetaclass );
	}

	return &g_subGraphMetaclass;
}

} // namespace

// BoxIO
// =====

namespace GafferModule
{

class BoxIOSerialiser : public NodeSerialiser
{

	bool childNeedsConstruction( const Gaffer::GraphComponent *child, const Serialisation &serialisation ) const override
	{
		const BoxIO *boxIO = child->parent<BoxIO>();
		if( child == boxIO->inPlugInternal() || child == boxIO->outPlugInternal() || child == boxIO->passThroughPlugInternal() )
		{
			// We'll serialise a `setup()` call to construct these.
			return false;
		}
		return NodeSerialiser::childNeedsConstruction( child, serialisation );
	}

	std::string postConstructor( const Gaffer::GraphComponent *graphComponent, const std::string &identifier, Serialisation &serialisation ) const override
	{
		std::string result = NodeSerialiser::postConstructor( graphComponent, identifier, serialisation );

		const BoxIO *boxIO = static_cast<const BoxIO *>( graphComponent );
		if( !boxIO->plug() )
		{
			// BoxIO::setup() hasn't been called yet.
			return result;
		}

		// Only serialise a call to setup() when we need to construct this node
		if( !Serialisation::acquireSerialiser( graphComponent->parent() )->childNeedsConstruction(
			graphComponent, serialisation ) )
		{
			return result;
		}

		if( result.size() )
		{
			result += "\n";
		}

		// Add a call to `setup()` to recreate the plugs.

		/// \todo Avoid creating a temporary plug.
		PlugPtr plug = boxIO->plug()->createCounterpart( boxIO->plug()->getName(), Plug::In );
		plug->setFlags( Plug::Dynamic, false );

		const Serialiser *plugSerialiser = Serialisation::acquireSerialiser( plug.get() );
		result += identifier + ".setup( " + plugSerialiser->constructor( plug.get(), serialisation ) + " )\n";

		return result;
	}

	std::string postScript( const Gaffer::GraphComponent *graphComponent, const std::string &identifier, Serialisation &serialisation ) const override
	{
		std::string result = NodeSerialiser::postScript( graphComponent, identifier, serialisation );

		const BoxIO *boxIO = static_cast<const BoxIO *>( graphComponent );
		if( !boxIO->plug() )
		{
			// BoxIO::setup() hasn't been called yet.
			return result;
		}

		const Plug *promoted = boxIO->promotedPlug();
		if( promoted && serialisation.identifier( promoted ) != "" )
		{
			return result;
		}

		// The BoxIO node has been set up, but its promoted plug isn't
		// being serialised (for instance, because someone is copying a
		// selection from inside a box). Add a `setupPromotedPlug()` call
		// so that the promoted plug will be created if we happen to be
		// pasted into another box.

		if( !result.empty() )
		{
			result += "\n";
		}
		result += identifier + ".setupPromotedPlug()\n";

		return result;
	}

};

} // namespace GafferModule

namespace
{

template<typename T>
void setup( T &n, const Plug &plug )
{
	IECorePython::ScopedGILRelease gilRelease;
	n.setup( &plug );
}

void setupPromotedPlug( BoxIO &b )
{
	IECorePython::ScopedGILRelease gilRelease;
	b.setupPromotedPlug();
}

PlugPtr plug( BoxIO &b )
{
	return b.plug();
}

PlugPtr promotedPlug( BoxIO &b )
{
	return b.promotedPlug();
}

PlugPtr promote( Plug &plug )
{
	IECorePython::ScopedGILRelease gilRelease;
	return BoxIO::promote( &plug );
}

void insert( Box &box )
{
	IECorePython::ScopedGILRelease gilRelease;
	BoxIO::insert( &box );
}

DependencyNodePtr acquireProcessor( EditScope &e, const std::string &type, bool createIfNecessary )
{
	IECorePython::ScopedGILRelease gilRelease;
	return e.acquireProcessor( type, createIfNecessary );
}

list processors( EditScope &e )
{
	list result;
	for( const auto &n : e.processors() )
	{
		result.append( DependencyNodePtr( n ) );
	}
	return result;
}

list registeredProcessors()
{
	list result;
	for( const auto &n : EditScope::registeredProcessors() )
	{
		result.append( n );
	}
	return result;
}

void registerProcessor( const std::string &name, object creator )
{
	EditScope::registerProcessor(
		name,
		[creator]() {
			IECorePython::ScopedGILLock gilLock;
			object n = creator();
			return extract<DependencyNodePtr>( n )();
		}
	);
}

} // namespace

// Reference
// =========

namespace
{

struct ReferenceLoadedSlotCaller
{
	void operator()( boost::python::object slot, ReferencePtr r )
	{
		try
		{
			slot( r );
		}
		catch( const error_already_set & )
		{
			IECorePython::ExceptionAlgo::translatePythonException();
		}
	}
};

void load( Reference &r, const std::filesystem::path &f )
{
	IECorePython::ScopedGILRelease gilRelease;
	r.load( f );
}

} // namespace

void GafferModule::bindSubGraph()
{
	using SubGraphWrapper = DependencyNodeWrapper<SubGraph>;
	DependencyNodeClass<SubGraph, SubGraphWrapper> subGraphClass;
	subGraphClass
		.def( "instanceCreatedSignal", &SubGraph::instanceCreatedSignal, return_value_policy<reference_existing_object>() )
		.staticmethod( "instanceCreatedSignal" )
		.def( "exportReference", &SubGraph::exportReference )
		.def( "loadReference", &loadReferenceWrapper )
		.def( "isReference", &SubGraph::isReference )
		.def( "referenceFileName", &SubGraph::referenceFileName, return_value_policy<copy_const_reference>() )
		.def( "referenceChangedSignal", &SubGraph::referenceChangedSignal, return_internal_reference<1>() )
		.def( "hasMetadataEdit", &SubGraph::hasMetadataEdit )
		.def( "isChildEdit", &SubGraph::isChildEdit )
	;

	// Install our custom metaclass.
	Py_SET_TYPE( subGraphClass.ptr(), subGraphMetaclass() );

	SignalClass<SubGraph::SubGraphSignal, DefaultSignalCaller<SubGraph::SubGraphSignal>, SubGraphSlotCaller >( "SubGraphSignal" );

	Serialisation::registerSerialiser( SubGraph::staticTypeId(), new SubGraphSerialiser );

	using BoxWrapper = DependencyNodeWrapper<Box>;

	DependencyNodeClass<Box, BoxWrapper> boxClass;
	boxClass
		.def( "exportForReference", &Box::exportForReference )
		.def( "create", &createWrapper )
		.staticmethod( "create" )
	;

	// Install our custom metaclass.
	Py_SET_TYPE( boxClass.ptr(), subGraphMetaclass() );

	NodeClass<BoxIO>( nullptr, no_init )
		.def( "setup", &setup<BoxIO>, ( arg( "plug" ) = object() ) )
		.def( "setupPromotedPlug", &setupPromotedPlug )
		.def( "plug", &plug )
		.def( "promotedPlug", &promotedPlug )
		.def( "promote", &promote )
		.staticmethod( "promote" )
		.def( "insert", &insert )
		.staticmethod( "insert" )
		.def( "canInsert", &BoxIO::canInsert )
		.staticmethod( "canInsert" )
	;

	Serialisation::registerSerialiser( BoxIO::staticTypeId(), new BoxIOSerialiser );

	NodeClass<BoxIn>();
	NodeClass<BoxOut>();

	NodeClass<Reference> referenceClass;
	referenceClass
		.def( "load", &load )
		.def( "fileName", &Reference::fileName, return_value_policy<copy_const_reference>() )
		.def( "referenceLoadedSignal", &Reference::referenceLoadedSignal, return_internal_reference<1>() )
	;

	// Install the default metaclass. Reference isn't wrapped, so doesn't need the custom one.
	Py_SET_TYPE( referenceClass.ptr(), boost::python::objects::class_metatype().get() );

	SignalClass<Reference::ReferenceLoadedSignal, DefaultSignalCaller<Reference::ReferenceLoadedSignal>, ReferenceLoadedSlotCaller >( "ReferenceLoadedSignal" );

	NodeClass<EditScope>()
		.def( "setup", &setup<EditScope>, ( arg( "plug" ) ) )
		.def( "acquireProcessor", &acquireProcessor, ( arg( "type" ), arg( "createIfNecessary" ) = true ) )
		.def( "processors", &processors )
		.def( "registerProcessor", &registerProcessor )
		.staticmethod( "registerProcessor" )
		.def( "deregisterProcessor", &EditScope::deregisterProcessor )
		.staticmethod( "deregisterProcessor" )
		.def( "registeredProcessors", &registeredProcessors )
		.staticmethod( "registeredProcessors" )
	;

}
